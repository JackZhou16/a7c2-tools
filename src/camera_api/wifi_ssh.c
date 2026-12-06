/* Wi-Fi events start/stop SSH. Blocking netlink poll; no polling/timers. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <ifaddrs.h>
#include <stdint.h>
#ifndef WIFI_SSH_TEST
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
#else
struct nlmsghdr { uint32_t nlmsg_len; uint16_t nlmsg_type, nlmsg_flags; uint32_t nlmsg_seq, nlmsg_pid; };
struct ifinfomsg { unsigned char ifi_family, __ifi_pad; unsigned short ifi_type; int ifi_index; unsigned ifi_flags, ifi_change; };
struct ifaddrmsg { unsigned char ifa_family, ifa_prefixlen, ifa_flags, ifa_scope; uint32_t ifa_index; };
#define NLMSG_NOOP 1
#define NLMSG_DONE 3
#define RTM_NEWLINK 16
#define RTM_DELLINK 17
#define RTM_NEWADDR 20
#define RTM_DELADDR 21
#endif
#include <net/if.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#ifndef SERVICE_ROOT
#define SERVICE_ROOT "/usr/lib/a7c2-tools/ssh"
#endif
#ifndef STATE_ROOT
#define STATE_ROOT "/tmp_wbshd"
#endif
#ifndef BUSYBOX
#define BUSYBOX "/bin/busybox"
#endif
#ifndef STOP_TERM_STEPS
#define STOP_TERM_STEPS 30
#endif
#ifndef STOP_KILL_STEPS
#define STOP_KILL_STEPS 10
#endif
#ifndef STOP_STEP_MS
#define STOP_STEP_MS 50
#endif
static volatile sig_atomic_t quitting,child_changed;
static int wake_pipe[2]={-1,-1};
static void wake_write(void) {
    int saved=errno;
    if(wake_pipe[1]>=0){unsigned char b=1;ssize_t r=write(wake_pipe[1],&b,1);(void)r;}
    errno=saved;
}
static void stop_signal(int sig){(void)sig;quitting=1;wake_write();}
static void child_signal(int sig){(void)sig;child_changed=1;wake_write();}
static void drain_wake(void) {
    unsigned char buf[64];
    while(wake_pipe[0]>=0&&read(wake_pipe[0],buf,sizeof(buf))>0){}
}
static int open_wake_pipe(void) {
    if(pipe(wake_pipe))return -1;
    for(int i=0;i<2;i++){
        int fl=fcntl(wake_pipe[i],F_GETFL,0);
        if(fl<0||fcntl(wake_pipe[i],F_SETFL,fl|O_NONBLOCK)||fcntl(wake_pipe[i],F_SETFD,FD_CLOEXEC)){
            close(wake_pipe[0]);close(wake_pipe[1]);wake_pipe[0]=wake_pipe[1]=-1;return -1;
        }
    }
    return 0;
}
static void wifi_address_ex(char *out,size_t size,unsigned *ifindex) {
    struct ifaddrs *all=NULL;out[0]=0;if(ifindex)*ifindex=0;if(getifaddrs(&all))return;
    for(struct ifaddrs *a=all;a;a=a->ifa_next) {
        if(!a->ifa_name||!a->ifa_addr||a->ifa_addr->sa_family!=AF_INET)continue;
        if((a->ifa_flags&IFF_LOOPBACK)||!(a->ifa_flags&IFF_UP)||!(a->ifa_flags&IFF_RUNNING))continue;
        if(strncmp(a->ifa_name,"wlan",4)&&strncmp(a->ifa_name,"p2p",3)) {
            char path[128];snprintf(path,sizeof(path),"/sys/class/net/%s/wireless",a->ifa_name);struct stat st;
            if(stat(path,&st))continue;
        }
        struct sockaddr_in *address=(struct sockaddr_in*)a->ifa_addr;
        if(address->sin_addr.s_addr&&inet_ntop(AF_INET,&address->sin_addr,out,size)){
            if(ifindex)*ifindex=if_nametoindex(a->ifa_name);
            break;
        }
    }
    freeifaddrs(all);
}
#ifdef WIFI_SSH_TEST
static void wifi_address(char *out,size_t size) {wifi_address_ex(out,size,NULL);}
#endif
/* Filter netlink traffic so wireless scans/RSSI/loopback link chatter do not
   wake getifaddrs()+sysfs stat() unless an event can change Wi-Fi SSH state. */
static int netlink_needs_refresh(const unsigned char *buf,size_t len,int has_active,unsigned active_ifindex) {
    if(!buf||len<sizeof(struct nlmsghdr))return 1;
    size_t off=0;int saw_msg=0;
    while(off+sizeof(struct nlmsghdr)<=len) {
        struct nlmsghdr nh;memcpy(&nh,buf+off,sizeof(nh));
        if(nh.nlmsg_len<sizeof(nh)||nh.nlmsg_len>len-off)return 1;
        saw_msg=1;
        size_t payload_off=off+sizeof(nh),payload_len=nh.nlmsg_len-sizeof(nh);
        if(nh.nlmsg_type==RTM_NEWADDR)return 1;
        if(nh.nlmsg_type==RTM_DELADDR) {
            if(payload_len<sizeof(struct ifaddrmsg))return 1;
            if(has_active) {
                struct ifaddrmsg ifa;memcpy(&ifa,buf+payload_off,sizeof(ifa));
                if(!active_ifindex||ifa.ifa_index==active_ifindex)return 1;
            }
        } else if(nh.nlmsg_type==RTM_NEWLINK) {
            if(payload_len<sizeof(struct ifinfomsg))return 1;
            struct ifinfomsg ifi;memcpy(&ifi,buf+payload_off,sizeof(ifi));
            if(!(ifi.ifi_flags&IFF_LOOPBACK)) {
                int ready=(ifi.ifi_flags&(IFF_UP|IFF_RUNNING))==(IFF_UP|IFF_RUNNING);
                if(!has_active) {
                    if(ready)return 1;
                } else if(!active_ifindex||(ifi.ifi_index>0&&(unsigned)ifi.ifi_index==active_ifindex)) {
                    if(!ready)return 1;
                }
            }
        } else if(nh.nlmsg_type==RTM_DELLINK) {
            if(payload_len<sizeof(struct ifinfomsg))return 1;
            if(has_active) {
                struct ifinfomsg ifi;memcpy(&ifi,buf+payload_off,sizeof(ifi));
                if(!active_ifindex||(ifi.ifi_index>0&&(unsigned)ifi.ifi_index==active_ifindex))return 1;
            }
        } else if(nh.nlmsg_type!=NLMSG_NOOP&&nh.nlmsg_type!=NLMSG_DONE) {
            return 1;
        }
        size_t step=((size_t)nh.nlmsg_len+3U)&~(size_t)3U;
        if(step<nh.nlmsg_len||step>len-off)break;
        off+=step;
    }
    return !saw_msg;
}
static void cleanup_session_dir(void) {
    unlink(STATE_ROOT "/a7c2-ssh-boot/dropbear");
    unlink(STATE_ROOT "/a7c2-ssh-boot/hostkey");
    unlink(STATE_ROOT "/a7c2-ssh-boot/password.hash");
    unlink(STATE_ROOT "/a7c2-ssh-boot/authorized_keys");
    unlink(STATE_ROOT "/a7c2-ssh-boot/dropbear.pid");
    rmdir(STATE_ROOT "/a7c2-ssh-boot");
}
static int reap_child(pid_t *child) {
    if(*child<=0)return 0;
    pid_t pid=*child;
    siginfo_t status={0};
    if(waitid(P_PID,(id_t)pid,&status,WEXITED|WNOHANG|WNOWAIT)){
        if(errno!=ECHILD)return 0;
    }else{
        if(!status.si_pid)return 0;
        /* Keep the leader's ID reserved until its remaining group is stopped.
           Camera write transactions detach from this group before writing. */
        kill(-pid,SIGKILL);
        if(waitpid(pid,NULL,WNOHANG)!=pid)return 0;
    }
    *child=0;
    cleanup_session_dir();
    return 1;
}
static int wait_child_bounded(pid_t *child,int steps) {
    if(wake_pipe[0]>=0)drain_wake();
    for(int i=0;i<steps;i++) {
        if(reap_child(child))return 1;
        if(wake_pipe[0]>=0) {
            struct pollfd pfd={.fd=wake_pipe[0],.events=POLLIN};
            int pr=poll(&pfd,1,STOP_STEP_MS);
            if(pr>0&&(pfd.revents&POLLIN))drain_wake();
        } else {
            struct timespec ts={.tv_sec=STOP_STEP_MS/1000,.tv_nsec=(STOP_STEP_MS%1000)*1000000L};
            nanosleep(&ts,NULL);
        }
    }
    return reap_child(child);
}
static void detach_daemon(void) {
    (void)setsid();
    if(chdir("/")){/* best-effort root cwd */}
    struct rlimit rl={.rlim_cur=1024,.rlim_max=1024};
    if(getrlimit(RLIMIT_NOFILE,&rl)||rl.rlim_cur>1024)rl.rlim_cur=1024;
    for(rlim_t fd=3;fd<rl.rlim_cur;fd++)close((int)fd);
}
static int stop_service(pid_t *child) {
    if(*child<=0||reap_child(child))return 1;
    pid_t pid=*child;
    if(kill(-pid,SIGTERM)&&errno==ESRCH)kill(pid,SIGTERM);
    if(wait_child_bounded(child,STOP_TERM_STEPS))return 1;
    kill(-pid,SIGKILL);kill(pid,SIGKILL);
    return wait_child_bounded(child,STOP_KILL_STEPS);
}
#ifndef WIFI_SSH_TEST
int main(void) {
    detach_daemon();
    int lock=open(STATE_ROOT "/a7c2-wifi-ssh.lock",O_CREAT|O_RDWR|O_NOFOLLOW|O_CLOEXEC,0600);
    if(lock<0||flock(lock,LOCK_EX|LOCK_NB)){if(lock>=0)close(lock);return 1;}
    if(open_wake_pipe()){close(lock);return 2;}
    int fd=socket(AF_NETLINK,SOCK_RAW|SOCK_CLOEXEC,NETLINK_ROUTE);
    struct sockaddr_nl address={.nl_family=AF_NETLINK,.nl_groups=RTMGRP_LINK|RTMGRP_IPV4_IFADDR};
    if(fd<0||bind(fd,(struct sockaddr*)&address,sizeof(address))){
        if(fd>=0)close(fd);close(wake_pipe[0]);close(wake_pipe[1]);close(lock);return 2;
    }
    struct sigaction stop_act={.sa_handler=stop_signal};sigemptyset(&stop_act.sa_mask);
    sigaction(SIGTERM,&stop_act,NULL);sigaction(SIGINT,&stop_act,NULL);sigaction(SIGHUP,&stop_act,NULL);
    struct sigaction chld_act={.sa_handler=child_signal,.sa_flags=SA_NOCLDSTOP};sigemptyset(&chld_act.sa_mask);
    sigaction(SIGCHLD,&chld_act,NULL);
    signal(SIGPIPE,SIG_IGN);
    pid_t child=0;char active[INET_ADDRSTRLEN]={0};unsigned active_ifindex=0;int needs_refresh=1;
    while(!quitting) {
        if(child_changed){child_changed=0;drain_wake();reap_child(&child);}
        if(needs_refresh) {
            needs_refresh=0;
            char ready[INET_ADDRSTRLEN];unsigned ready_ifindex=0;
            wifi_address_ex(ready,sizeof(ready),&ready_ifindex);
            if(strcmp(ready,active)&&stop_service(&child)) {
                snprintf(active,sizeof(active),"%s",ready);
                active_ifindex=active[0]?ready_ifindex:0;
                if(active[0]&&!quitting) {
                    sigset_t blocked,previous;sigemptyset(&blocked);
                    sigaddset(&blocked,SIGTERM);sigaddset(&blocked,SIGINT);
                    sigaddset(&blocked,SIGHUP);sigaddset(&blocked,SIGCHLD);
                    sigprocmask(SIG_BLOCK,&blocked,&previous);
                    child=fork();
                    if(!child){
                        signal(SIGTERM,SIG_DFL);signal(SIGINT,SIG_DFL);signal(SIGHUP,SIG_DFL);
                        signal(SIGCHLD,SIG_DFL);signal(SIGPIPE,SIG_DFL);
                        setpgid(0,0);close(fd);close(lock);close(wake_pipe[0]);close(wake_pipe[1]);
                        sigprocmask(SIG_SETMASK,&previous,NULL);
                        execl(BUSYBOX,"busybox","sh",SERVICE_ROOT "/boot.sh",active,(char*)0);_exit(127);
                    }
                    if(child>0)setpgid(child,child);
                    else {child=0;active[0]=0;active_ifindex=0;}
                    sigprocmask(SIG_SETMASK,&previous,NULL);
                }
            } else if(active[0]&&!strcmp(ready,active)&&ready_ifindex) {
                active_ifindex=ready_ifindex;
            }
        }
        if(quitting)break;
        reap_child(&child);
        struct pollfd fds[2]={{.fd=fd,.events=POLLIN},{.fd=wake_pipe[0],.events=POLLIN}};
        int pr=poll(fds,2,-1);
        if(pr<0){if(errno==EINTR)continue;break;}
        if(fds[1].revents&(POLLERR|POLLHUP|POLLNVAL))break;
        if(fds[1].revents&POLLIN)drain_wake();
        if(quitting)break;
        if(fds[0].revents&(POLLHUP|POLLNVAL))break;
        if(fds[0].revents&(POLLIN|POLLERR)) {
            int fatal=0,drained=0;
            for(int k=0;k<256;k++) {
                unsigned char messages[8192];ssize_t n=recv(fd,messages,sizeof(messages),MSG_DONTWAIT);
                if(n>0){
                    drained=1;
                    if(!needs_refresh&&netlink_needs_refresh(messages,(size_t)n,active[0]!=0,active_ifindex))
                        needs_refresh=1;
                    continue;
                }
                if(n==0){fatal=1;break;}
                if(errno==EAGAIN||errno==EWOULDBLOCK)break;
                if(errno==ENOBUFS){drained=1;needs_refresh=1;continue;}
                if(errno==EINTR)continue;
                fatal=1;break;
            }
            if(!fatal&&!drained&&(fds[0].revents&POLLERR)) {
                int so_err=0;socklen_t so_len=sizeof(so_err);
                if(!getsockopt(fd,SOL_SOCKET,SO_ERROR,&so_err,&so_len)&&so_err==ENOBUFS)needs_refresh=1;
                else fatal=1;
            }
            if(fatal)break;
            if(!needs_refresh&&drained) {
                unsigned char peek;
                if(recv(fd,&peek,1,MSG_DONTWAIT|MSG_PEEK)>0)needs_refresh=1;
            }
        }
    }
    int stopped=stop_service(&child);
    if(stopped)cleanup_session_dir();
    close(fd);close(wake_pipe[0]);close(wake_pipe[1]);close(lock);return stopped?0:1;
}
#endif
