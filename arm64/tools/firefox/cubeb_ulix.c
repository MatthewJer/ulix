/*
 * Sound output of Firefox on Ulix: a stream of cubeb is a connection to the mixer mixd (chapter "The Mixer Daemon", lit/mixer.nw).
 *
 * This program is made available under an ISC-style license.  See the accompanying file LICENSE for details.
 *
 * Every playing stream has a thread. It asks Firefox for 20 ms of sound, makes 16 bit stereo of it and writes that to the mixer. The write sleeps while the
 * queue of the mixer is full, so the loudspeaker sets the pace. There is no recording.
 */
#include "cubeb-internal.h"
#include "cubeb/cubeb.h"
#include "mixer.h"

#include <pthread.h>
#include <stdlib.h>
#include <time.h>

#define RATE 48000                                       /* of the mixer; it converts other rates */

static struct cubeb_ops const ulix_ops;

struct cubeb { struct cubeb_ops const * ops; };

struct cubeb_stream {                                    /* (cubeb.c wants the context first and the user pointer second) */
  cubeb * context;
  void * user;
  cubeb_data_callback data;
  cubeb_state_callback state;
  unsigned rate, channels;
  int is_float, has_thread;
  float volume;
  volatile int running;
  pthread_t thread;
  pthread_mutex_t lock;                                  /* for the next two and the volume */
  uint64_t sent;                                         /* frames that went to the mixer */
  double sent_end;                                       /* the time when the last of them will have been heard */
};

static double now(void) { struct timespec t;  clock_gettime(CLOCK_MONOTONIC, &t);  return t.tv_sec + t.tv_nsec / 1e9; }

int ulix_init(cubeb ** context, char const * name) {
  static struct cubeb ulix = { &ulix_ops };
  int fd = mix_connect();
  (void) name;
  if (fd < 0) return CUBEB_ERROR;                        /* mixd does not run: Firefox plays without sound */
  close(fd);
  *context = &ulix;
  return CUBEB_OK;
}
static void ulix_destroy(cubeb * context) { (void) context; }
static char const * ulix_backend_id(cubeb * context) { (void) context;  return "ulix"; }
static int ulix_max_channels(cubeb * context, uint32_t * n) { (void) context;  *n = 2;  return CUBEB_OK; }
static int ulix_preferred_rate(cubeb * context, uint32_t * rate) { (void) context;  *rate = RATE;  return CUBEB_OK; }
static int ulix_min_latency(cubeb * context, cubeb_stream_params p, uint32_t * frames) { (void) context;  *frames = p.rate / 10;  return CUBEB_OK; }

static short sample(cubeb_stream const * s, void const * from, long i, float volume) {
  float v = volume * (s->is_float ? ((float const *) from)[i] * 32767.0f : ((short const *) from)[i]);
  return v > 32767 ? 32767 : v < -32768 ? -32768 : (short) v;
}

static void * play(void * arg) {
  cubeb_stream * s = arg;
  long want = s->rate / 50, n = want;
  float * in = calloc(want * s->channels, sizeof(float));
  short * out = calloc(want * 2, sizeof(short));
  int mixer = in && out ? mix_open(s->rate, 100, NULL) : -1, failed = mixer < 0;
  while (s->running && !failed && n == want) {
    n = s->data(s, s->user, NULL, in, want);
    if (n < 0) { failed = 1;  break; }
    pthread_mutex_lock(&s->lock);
    float volume = s->volume;
    if (s->sent_end < now()) s->sent_end = now();        /* the queue is empty: it is heard at once */
    s->sent_end += (double) n / s->rate;
    s->sent += n;
    pthread_mutex_unlock(&s->lock);
    for (long i = 0; i < n; i++) {
      out[2 * i] = sample(s, in, i * s->channels, volume);
      out[2 * i + 1] = sample(s, in, i * s->channels + s->channels - 1, volume);
    }
    if (n > 0 && mix_write_all(mixer, out, 4 * n) < 0) failed = 1;       /* the mixer has gone */
  }
  if (mixer >= 0) close(mixer);                          /* (what it has already is still played) */
  free(in);
  free(out);
  if (failed) s->state(s, s->user, CUBEB_STATE_ERROR);
  else if (s->running) {                                 /* Firefox had fewer frames than wanted: that was the end */
    while (s->running && now() < s->sent_end) nanosleep(&(struct timespec) { 0, 10000000 }, NULL);
    if (s->running) s->state(s, s->user, CUBEB_STATE_DRAINED);
  }
  return NULL;
}

static int ulix_start(cubeb_stream * s) {
  if (s->has_thread) return CUBEB_OK;
  s->running = 1;
  if (pthread_create(&s->thread, NULL, play, s) != 0) { s->running = 0;  return CUBEB_ERROR; }
  s->has_thread = 1;
  s->state(s, s->user, CUBEB_STATE_STARTED);
  return CUBEB_OK;
}

static void end_thread(cubeb_stream * s) {
  s->running = 0;
  if (s->has_thread) pthread_join(s->thread, NULL);
  s->has_thread = 0;
}
static int ulix_stop(cubeb_stream * s) { end_thread(s);  s->state(s, s->user, CUBEB_STATE_STOPPED);  return CUBEB_OK; }
static void ulix_stream_destroy(cubeb_stream * s) { end_thread(s);  pthread_mutex_destroy(&s->lock);  free(s); }

static int ulix_stream_init(cubeb * context, cubeb_stream ** stream, char const * name, cubeb_devid in_device, cubeb_stream_params * in, cubeb_devid out_device,
                            cubeb_stream_params * out, unsigned latency, cubeb_data_callback data, cubeb_state_callback state, void * user) {
  (void) name, (void) in_device, (void) out_device, (void) latency;
  if (in || !out || (out->prefs & CUBEB_STREAM_PREF_LOOPBACK)) return CUBEB_ERROR_NOT_SUPPORTED;
  if (out->channels > 2 || out->rate < 8000 || out->rate > 96000 || (out->format != CUBEB_SAMPLE_S16LE && out->format != CUBEB_SAMPLE_FLOAT32LE)) return CUBEB_ERROR_INVALID_FORMAT;
  cubeb_stream * s = calloc(1, sizeof *s);
  if (!s) return CUBEB_ERROR;
  s->context = context;  s->user = user;  s->data = data;  s->state = state;
  s->rate = out->rate;  s->channels = out->channels;  s->is_float = out->format == CUBEB_SAMPLE_FLOAT32LE;
  s->volume = 1;
  pthread_mutex_init(&s->lock, NULL);
  *stream = s;
  return CUBEB_OK;
}

static uint64_t waiting(cubeb_stream * s) {              /* frames that are sent and not heard yet */
  double w = (s->sent_end - now()) * s->rate;
  return w <= 0 ? 0 : w > s->sent ? s->sent : (uint64_t) w;
}
static int ulix_position(cubeb_stream * s, uint64_t * position) {
  pthread_mutex_lock(&s->lock);
  *position = s->sent - waiting(s);
  pthread_mutex_unlock(&s->lock);
  return CUBEB_OK;
}
static int ulix_latency(cubeb_stream * s, uint32_t * frames) {
  pthread_mutex_lock(&s->lock);
  *frames = (uint32_t) waiting(s);
  pthread_mutex_unlock(&s->lock);
  return CUBEB_OK;
}
static int ulix_set_volume(cubeb_stream * s, float volume) {
  pthread_mutex_lock(&s->lock);
  s->volume = volume;
  pthread_mutex_unlock(&s->lock);
  return CUBEB_OK;
}

static struct cubeb_ops const ulix_ops = {
  .init = ulix_init,
  .get_backend_id = ulix_backend_id,
  .get_max_channel_count = ulix_max_channels,
  .get_min_latency = ulix_min_latency,
  .get_preferred_sample_rate = ulix_preferred_rate,
  .destroy = ulix_destroy,
  .stream_init = ulix_stream_init,
  .stream_destroy = ulix_stream_destroy,
  .stream_start = ulix_start,
  .stream_stop = ulix_stop,
  .stream_get_position = ulix_position,
  .stream_get_latency = ulix_latency,
  .stream_set_volume = ulix_set_volume,
};
