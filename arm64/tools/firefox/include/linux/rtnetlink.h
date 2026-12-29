/* The four messages of the netlink protocol that the Rust crate "mtu" of Firefox wants to know, written after RFC 3549 (sections 2.2.2, 3.1.1 and 3.1.2).
   Ulix has no netlink: socket (AF_NETLINK) fails, and Firefox then uses the MTU of the Ethernet. */
#ifndef ULIX_LINUX_RTNETLINK_H
#define ULIX_LINUX_RTNETLINK_H
#include <stdint.h>
struct nlmsghdr  { uint32_t nlmsg_len;  uint16_t nlmsg_type, nlmsg_flags;  uint32_t nlmsg_seq, nlmsg_pid; };
struct rtattr    { unsigned short rta_len, rta_type; };
struct ifinfomsg { unsigned char ifi_family, __ifi_pad;  unsigned short ifi_type;  int ifi_index;  unsigned ifi_flags, ifi_change; };
struct rtmsg     { unsigned char rtm_family, rtm_dst_len, rtm_src_len, rtm_tos, rtm_table, rtm_protocol, rtm_scope, rtm_type;  unsigned rtm_flags; };
#endif
