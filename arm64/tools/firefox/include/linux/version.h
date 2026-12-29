// Programs ask here for the version of Linux whose interface the system has. Ulix has the calls of a recent one, see lit/libc.nw for those that are missing.
#define KERNEL_VERSION(a, b, c) (((a) << 16) + ((b) << 8) + (c))
#define LINUX_VERSION_CODE KERNEL_VERSION (5, 10, 0)
