/* The numbers by which statfs names network file systems (the manual page statfs(2) lists them). NSS avoids locking its database on such a disk. */
#ifndef ULIX_LINUX_MAGIC_H
#define ULIX_LINUX_MAGIC_H
#define NFS_SUPER_MAGIC  0x6969
#define SMB_SUPER_MAGIC  0x517B
#define NCP_SUPER_MAGIC  0x564c
#define CODA_SUPER_MAGIC 0x73757245
#define AFS_SUPER_MAGIC  0x5346414F
#endif
