/* Experimental IPv4 UDP loopback backend. Included once by hle_net.c.
 * Host sockets are never exposed to the guest. No DNS or external traffic.
 * SDK errno/flags are FreeBSD-style, unlike the raw Horizon BSD IPC errno.
 * Scope: POSIX hosts; opt-in only, mutually exclusive with DM_COOP.
 */
#pragma once
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <poll.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <time.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>

#define LU_BASE 64
#define LU_MAX 192 /* below COOP_FD_BASE (256) and EFD_BASE (512) */
static pthread_mutex_t lu_mu = PTHREAD_MUTEX_INITIALIZER;
static struct { int used, fd, cloexec, no_offload; } lu_slots[LU_MAX];
int dm_lu_enabled(void) { const char *v = getenv("DM_LOCAL_UDP"); return v && !strcmp(v,"1") && !dm_coop_node(); }
static int lu_range(int s) { return s >= LU_BASE && s < LU_BASE+LU_MAX; }
int dm_lu_owns(int s) { return dm_lu_enabled() && lu_range(s); } /* includes stale handles */
static int lu_errno(int e) {
    switch (e) {
    case 0: return 0; case EPERM: return 1; case EINTR: return 4;
    case EBADF: return 9; case EACCES: return 13; case EFAULT: return 14;
    case EINVAL: return 22; case EMFILE: return 24; case ENFILE: return 23;
    case EPIPE: return 32; case ENOMEM: return 12; case EAGAIN: return 35;
    case EINPROGRESS: return 36; case EALREADY: return 37; case ENOTSOCK: return 38;
    case EDESTADDRREQ: return 39; case EMSGSIZE: return 40; case EPROTOTYPE: return 41;
    case ENOPROTOOPT: return 42; case EPROTONOSUPPORT: return 43;
    case EOPNOTSUPP: return 45; case EAFNOSUPPORT: return 47; case EADDRINUSE: return 48;
    case EADDRNOTAVAIL: return 49; case ENETDOWN: return 50; case ENETUNREACH: return 51;
    case ENETRESET: return 52; case ECONNABORTED: return 53; case ECONNRESET: return 54;
    case ENOBUFS: return 55; case EISCONN: return 56; case ENOTCONN: return 57;
    case ESHUTDOWN: return 58; case ETIMEDOUT: return 60; case ECONNREFUSED: return 61;
    case EHOSTUNREACH: return 65; default: return 5; /* EIO, never fake success */
    }
}
static long lu_fail(int e) { dm_sk_seterr(lu_errno(e)); return -1; }
static int lu_dup(int s) {
    int h=-1, e=EBADF; pthread_mutex_lock(&lu_mu);
    if (lu_range(s) && lu_slots[s-LU_BASE].used) { h=fcntl(lu_slots[s-LU_BASE].fd,F_DUPFD_CLOEXEC,0); e=errno; }
    pthread_mutex_unlock(&lu_mu); if(h<0) lu_fail(e); return h;
}
static long lu_finish(int h, long r, int e) { close(h); return r<0?lu_fail(e):r; }
/* Nintendo sockaddr_in: length, family, BE port, IPv4 bytes, padding. */
static int lu_addr(const void *v,unsigned n,struct sockaddr_in *a,int wildcard) {
    const unsigned char *p=v; memset(a,0,sizeof *a);
    if(!p || n<16 || (p[0] && p[0]!=16)) return EINVAL;
    if(p[1]!=2) return EAFNOSUPPORT;
    a->sin_family=AF_INET;
#if defined(__APPLE__)
    a->sin_len=sizeof *a;
#endif
    memcpy(&a->sin_port,p+2,2); memcpy(&a->sin_addr,p+4,4);
    if(wildcard && a->sin_addr.s_addr==0) a->sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    if((ntohl(a->sin_addr.s_addr)>>24)!=127) return ENETUNREACH;
    return 0;
}
static void lu_out(void *v,unsigned *n,const struct sockaddr_in *a) {
    unsigned char p[16]={16,2}; memcpy(p+2,&a->sin_port,2); memcpy(p+4,&a->sin_addr,4);
    unsigned size=*n<16?*n:16; if(size) memcpy(v,p,size); *n=16;
}
int dm_lu_socket(int family,int type,int proto) {
    if(family!=2) return lu_fail(EAFNOSUPPORT);
    if(type!=2 || (proto!=0 && proto!=17)) return lu_fail(EPROTONOSUPPORT);
    int h=socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP); if(h<0) return lu_fail(errno);
    if(fcntl(h,F_SETFD,FD_CLOEXEC)<0) { int e=errno; close(h); return lu_fail(e); }
    /* Always bind before any possible send: never accept from non-loopback interfaces.
       Defer binding until explicit bind or first send/connect (kernel auto-bind otherwise). */
    pthread_mutex_lock(&lu_mu); int i=0; while(i<LU_MAX && lu_slots[i].used) i++;
    if(i<LU_MAX) { lu_slots[i].used=1; lu_slots[i].fd=h; lu_slots[i].cloexec=0; lu_slots[i].no_offload=0; }
    pthread_mutex_unlock(&lu_mu);
    if(i==LU_MAX) { close(h); return lu_fail(EMFILE); }
    LOG("local UDP: Socket family=%d type=%d protocol=%d -> %d",family,type,proto,LU_BASE+i);
    return LU_BASE+i;
}
int dm_lu_close(int s) {
    pthread_mutex_lock(&lu_mu); int i=s-LU_BASE;
    if(!lu_range(s)||!lu_slots[i].used) { pthread_mutex_unlock(&lu_mu); return lu_fail(EBADF); }
    int h=lu_slots[i].fd; lu_slots[i].used=0; close(h); pthread_mutex_unlock(&lu_mu); return 0;
}
void dm_lu_finalize(void) {
    pthread_mutex_lock(&lu_mu);
    for(int i=0;i<LU_MAX;i++) if(lu_slots[i].used) {close(lu_slots[i].fd);lu_slots[i].used=0;}
    pthread_mutex_unlock(&lu_mu);
}
/* Serialize implicit bind with other bind/connect/send operations across dup fds. */
static int lu_autobind(int h) {
    struct sockaddr_in a; socklen_t n=sizeof a; int e=0;
    pthread_mutex_lock(&lu_mu);
    if(getsockname(h,(struct sockaddr*)&a,&n)<0) e=errno;
    else if(!a.sin_port) {
        memset(&a,0,sizeof a); a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
#if defined(__APPLE__)
        a.sin_len=sizeof a;
#endif
        if(bind(h,(struct sockaddr*)&a,sizeof a)<0) e=errno;
    }
    pthread_mutex_unlock(&lu_mu); return e;
}
int dm_lu_bind(int s,const void *v,unsigned n) {
    int h=lu_dup(s); if(h<0) return -1; struct sockaddr_in a; int e=lu_addr(v,n,&a,1);
    if(e) return lu_finish(h,-1,e);
    pthread_mutex_lock(&lu_mu); int r=bind(h,(struct sockaddr*)&a,sizeof a); e=errno; pthread_mutex_unlock(&lu_mu);
    LOG("local UDP: Bind fd=%d port=%u -> %d",s,(unsigned)ntohs(a.sin_port),r);
    return lu_finish(h,r,e);
}
int dm_lu_connect(int s,const void *v,unsigned n) {
    int h=lu_dup(s); if(h<0) return -1; struct sockaddr_in a; int e=lu_addr(v,n,&a,0);
    if(!e) e=lu_autobind(h); if(e) return lu_finish(h,-1,e);
    int r=connect(h,(struct sockaddr*)&a,sizeof a); e=errno; return lu_finish(h,r,e);
}
int dm_lu_name(int s,void *v,unsigned *n,int peer) {
    int h=lu_dup(s); if(h<0) return -1; if(!v||!n) return lu_finish(h,-1,EFAULT);
    struct sockaddr_in a; socklen_t len=sizeof a;
    int r=peer?getpeername(h,(struct sockaddr*)&a,&len):getsockname(h,(struct sockaddr*)&a,&len); int e=errno;
    if(!r) lu_out(v,n,&a); return lu_finish(h,r,e);
}
static int lu_flags(int f,int recvop,int *out) {
    int r=0, allowed=0x80; if(f&0x80) r|=MSG_DONTWAIT;
    if(recvop) { allowed|=0x2|0x10|0x40; if(f&2) r|=MSG_PEEK; if(f&0x10) r|=MSG_TRUNC; if(f&0x40) r|=MSG_WAITALL; }
    if(f&~allowed) return EOPNOTSUPP; *out=r; return 0;
}
long dm_lu_send(int s,const void *b,unsigned long n,int f,const void *v,unsigned al) {
    int h=lu_dup(s); if(h<0) return -1; struct sockaddr_in a; int flags,e=lu_flags(f,0,&flags);
    if(!e && v) e=lu_addr(v,al,&a,0); if(!e) e=lu_autobind(h); if(e) return lu_finish(h,-1,e);
    dm_thread_native_wait(1); long r=sendto(h,b,n,flags,v?(struct sockaddr*)&a:NULL,v?sizeof a:0); e=errno; dm_thread_native_wait(0);
    return lu_finish(h,r,e);
}
long dm_lu_recv(int s,void *b,unsigned long n,int f,void *v,unsigned *al) {
    int h=lu_dup(s); if(h<0) return -1; int flags,e=lu_flags(f,1,&flags);
    if(v&&!al) e=EFAULT; if(e) return lu_finish(h,-1,e);
    /* No implicit bind on receive: require an explicit or previous implicit bind. */
    struct sockaddr_in a; socklen_t len=sizeof a;
    dm_thread_native_wait(1); long r=recvfrom(h,b,n,flags,(struct sockaddr*)&a,&len); e=errno; dm_thread_native_wait(0);
    if(r>=0 && v) lu_out(v,al,&a); return lu_finish(h,r,e);
}
int dm_lu_shutdown(int s,int how) {
    int h=lu_dup(s); if(h<0) return -1; if(how<0||how>2) return lu_finish(h,-1,EINVAL);
    int r=shutdown(h,how),e=errno; return lu_finish(h,r,e);
}
int dm_lu_not_stream(int s) { int h=lu_dup(s); if(h<0) return -1; return lu_finish(h,-1,EOPNOTSUPP); }
int dm_lu_fcntl(int s,int c,long a) {
    if(c==1||c==2) { pthread_mutex_lock(&lu_mu); int i=s-LU_BASE; int r=-1;
        if(lu_range(s)&&lu_slots[i].used) { if(c==1) r=lu_slots[i].cloexec; else {lu_slots[i].cloexec=(a&1)!=0;r=0;} }
        pthread_mutex_unlock(&lu_mu); return r<0?lu_fail(EBADF):r; }
    int h=lu_dup(s); if(h<0) return -1; int r=-1,e=EINVAL;
    if(c==3) {r=fcntl(h,F_GETFL); e=errno; if(r>=0) r=2|((r&O_NONBLOCK)?4:0);}
    else if(c==4) {int old=fcntl(h,F_GETFL); e=errno; if(old>=0) {r=fcntl(h,F_SETFL,(old&~O_NONBLOCK)|((a&4)?O_NONBLOCK:0)); e=errno;}}
    return lu_finish(h,r,e);
}
static int lu_opt(int level,int opt,int *l,int *o) {
    if(level!=0xffff) return ENOPROTOOPT; *l=SOL_SOCKET;
    switch(opt) {case 4:*o=SO_REUSEADDR;break; case 8:*o=SO_KEEPALIVE;break; case 0x20:*o=SO_BROADCAST;break;
    case 0x1001:*o=SO_SNDBUF;break; case 0x1002:*o=SO_RCVBUF;break; case 0x1007:*o=SO_ERROR;break; case 0x1008:*o=SO_TYPE;break;
    default:return ENOPROTOOPT;} return 0;
}
/* SO_NO_OFFLOAD is a guest policy flag: this backend never uses a physical
 * interface or requests UDP offload. Preserve the requested value for reads;
 * do not silently accept any other unknown option. Host loopback GSO and
 * full Horizon interface offload semantics are outside this backend. */
static int lu_offload_opt(int s,void *v,unsigned n,int write) {
    if(!v||n<4)return lu_fail(EINVAL);
    pthread_mutex_lock(&lu_mu); int i=s-LU_BASE;
    if(!lu_range(s)||!lu_slots[i].used) {pthread_mutex_unlock(&lu_mu);return lu_fail(EBADF);}
    if(write) {int val;memcpy(&val,v,4);lu_slots[i].no_offload=val!=0;}
    else memcpy(v,&lu_slots[i].no_offload,4);
    pthread_mutex_unlock(&lu_mu);return 0;
}
int dm_lu_setopt(int s,int level,int opt,const void *v,unsigned n) {
    if(level==0xffff&&opt==0x4000)return lu_offload_opt(s,(void*)v,n,1);
    int h=lu_dup(s); if(h<0)return -1; int l,o,e=lu_opt(level,opt,&l,&o),val;
    if(!e && (!v||n<4)) e=EINVAL; if(e)return lu_finish(h,-1,e); memcpy(&val,v,4);
    int r=setsockopt(h,l,o,&val,sizeof val);e=errno;return lu_finish(h,r,e);
}
int dm_lu_getopt(int s,int level,int opt,void *v,unsigned *n) {
    if(level==0xffff&&opt==0x4000) {if(!n)return lu_fail(EFAULT);int r=lu_offload_opt(s,v,*n,0);if(!r)*n=4;return r;}
    int h=lu_dup(s);if(h<0)return -1;int l,o,e=lu_opt(level,opt,&l,&o),val=0;
    if(!e&&(!v||!n||*n<4))e=EINVAL;if(e)return lu_finish(h,-1,e);socklen_t len=sizeof val;
    int r=getsockopt(h,l,o,&val,&len);e=errno;if(!r){if(o==SO_ERROR)val=lu_errno(val);if(o==SO_TYPE)val=2;memcpy(v,&val,4);*n=4;}return lu_finish(h,r,e);
}
/* One nonblocking poll pass. The caller combines it with existing eventfd polling. */
static int lu_poll_one(int s,int events) {
    int h=-1, e=EBADF; pthread_mutex_lock(&lu_mu);
    if(lu_range(s)&&lu_slots[s-LU_BASE].used) { h=fcntl(lu_slots[s-LU_BASE].fd,F_DUPFD_CLOEXEC,0); e=errno; }
    pthread_mutex_unlock(&lu_mu); if(h<0) return e==EBADF?0x20:lu_fail(e); struct pollfd p={.fd=h};
    if(events&(1|0x40))p.events|=POLLIN; if(events&4)p.events|=POLLOUT; if(events&2)p.events|=POLLPRI;
    int r=poll(&p,1,0); e=errno;close(h);if(r<0)return lu_fail(e);
    int v=0;if(p.revents&POLLIN)v|=events&(1|0x40);if(p.revents&POLLOUT)v|=events&4;if(p.revents&POLLPRI)v|=events&2;
    if(p.revents&POLLERR)v|=8;if(p.revents&POLLHUP)v|=16;if(p.revents&POLLNVAL)v|=32;return v;
}
