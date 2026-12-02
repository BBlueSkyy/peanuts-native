// Controlled native API seam for the actual diagnostic copy/completion functions.
#include <pthread.h>
#include <stdarg.h>
#include "vka_depthdump.h"
#undef VLOG
static char messages[8192];static size_t messages_len;
__attribute__((format(printf,1,2))) static void vlog(const char *fmt,...) {va_list a;va_start(a,fmt);messages_len+=vsnprintf(messages+messages_len,sizeof messages-messages_len,fmt,a);va_end(a);}
#define VLOG(...) vlog(__VA_ARGS__)
static pthread_mutex_t g_tmu=PTHREAD_MUTEX_INITIALIZER;
static int g_ntreg;
static treg_ent table[8];static vka_img images[8];
typedef struct {vka_img *im;} smap_ent;static smap_ent maps[8];
static const treg_ent *treg_at(int id){return &table[id];}
static smap_ent *map_get(uint64_t serial){return serial<8?&maps[serial]:NULL;}
static struct {VkDevice dev;} V;
static int wait_pending, fail_create, fail_allocate;
static void im_unhold_locked(vka_img *im){assert(im->holds>0);im->holds--;}
static size_t buffer_bytes;static unsigned ncopies;static VkBufferImageCopy copies[8];static void *mapped;
static VkResult create_buffer(VkDevice d,const VkBufferCreateInfo *ci,const VkAllocationCallbacks *a,VkBuffer *b){(void)d;(void)a;if(fail_create)return VK_ERROR_OUT_OF_HOST_MEMORY;buffer_bytes=ci->size;*b=(VkBuffer)(uintptr_t)1;return VK_SUCCESS;}
static void requirements(VkDevice d,VkBuffer b,VkMemoryRequirements *r){(void)d;(void)b;*r=(VkMemoryRequirements){.size=buffer_bytes,.alignment=4,.memoryTypeBits=1};}
static uint32_t vka_mem_type(uint32_t bits,uint32_t want,uint32_t no){(void)bits;(void)want;(void)no;return 0;}
static VkResult allocate(VkDevice d,const VkMemoryAllocateInfo *ai,const VkAllocationCallbacks *a,VkDeviceMemory *m){(void)d;(void)a;if(fail_allocate)return VK_ERROR_OUT_OF_HOST_MEMORY;mapped=calloc(1,ai->allocationSize);*m=(VkDeviceMemory)(uintptr_t)mapped;return VK_SUCCESS;}
static VkResult bind(VkDevice d,VkBuffer b,VkDeviceMemory m,VkDeviceSize o){(void)d;(void)b;(void)m;(void)o;return VK_SUCCESS;}
static VkResult map(VkDevice d,VkDeviceMemory m,VkDeviceSize o,VkDeviceSize n,VkMemoryMapFlags f,void **out){(void)d;(void)m;(void)o;(void)n;(void)f;*out=mapped;return VK_SUCCESS;}
static void free_mem(VkDevice d,VkDeviceMemory m,const VkAllocationCallbacks *a){(void)d;(void)m;(void)a;free(mapped);mapped=NULL;}
static void unmap(VkDevice d,VkDeviceMemory m){(void)d;(void)m;}
static void destroy(VkDevice d,VkBuffer b,const VkAllocationCallbacks *a){(void)d;(void)b;(void)a;}
static void copy(VkCommandBuffer cb,VkImage image,VkImageLayout l,VkBuffer b,uint32_t n,const VkBufferImageCopy *r){(void)cb;(void)image;(void)l;(void)b;assert(n==1 && ncopies<8 && !(r->bufferOffset%4));copies[ncopies++]=*r;}
static void barrier(VkCommandBuffer cb,VkPipelineStageFlags a,VkPipelineStageFlags b,VkDependencyFlags f,uint32_t nm,const VkMemoryBarrier *m,uint32_t nb,const VkBufferMemoryBarrier *bm,uint32_t ni,const VkImageMemoryBarrier *im){(void)cb;(void)a;(void)b;(void)f;(void)nm;(void)m;(void)nb;(void)bm;(void)ni;(void)im;}
static void vka_barrier(VkCommandBuffer cb){(void)cb;}
static VkResult wait(VkDevice d,uint32_t n,const VkFence *f,VkBool32 all,uint64_t time){(void)d;(void)n;(void)f;(void)all;(void)time;return wait_pending?VK_TIMEOUT:VK_SUCCESS;}
static struct {PFN_vkCreateBuffer vkCreateBuffer;PFN_vkGetBufferMemoryRequirements vkGetBufferMemoryRequirements;PFN_vkAllocateMemory vkAllocateMemory;PFN_vkBindBufferMemory vkBindBufferMemory;PFN_vkMapMemory vkMapMemory;PFN_vkUnmapMemory vkUnmapMemory;PFN_vkFreeMemory vkFreeMemory;PFN_vkDestroyBuffer vkDestroyBuffer;PFN_vkCmdCopyImageToBuffer vkCmdCopyImageToBuffer;PFN_vkCmdPipelineBarrier vkCmdPipelineBarrier;PFN_vkWaitForFences vkWaitForFences;} vk={create_buffer,requirements,allocate,bind,map,unmap,free_mem,destroy,copy,barrier,wait};
PRODUCTION_DUMP
int main(int argc,char **argv) {
 assert(argc==2);int fired=0;assert(!vkdd_due(100,0,1,&fired));assert(!vkdd_due(10,20,1,&fired));assert(!vkdd_due(20,20,0,&fired));assert(vkdd_due(21,20,1,&fired));assert(!vkdd_due(22,20,1,&fired));
 unsigned formats[]={124,125,126,128,129,130};for(unsigned i=0;i<6;i++)assert(vkdd_bpb(formats[i])==(i==0||i==3?2:4));assert(!vkdd_bpb(127));assert(!vkdd_bpb(37));
 uint32_t d24[]={0xff000000,0xab800000,0xffffffff};vkdd_stats st=vkdd_scan(129,d24,sizeof d24);assert(st.n==3 && st.zero==1 && st.one==1 && !st.bad && st.min==0 && st.max==1);
 float d32[]={0,1,.25f,NAN,INFINITY,-INFINITY};st=vkdd_scan(130,d32,sizeof d32);assert(st.n==6 && st.bad==3 && st.zero==1 && st.one==1 && st.min==0 && st.max==1);
 uint16_t d16[]={0,32768,65535};st=vkdd_scan(128,d16,sizeof d16);assert(st.n==3 && st.zero==1 && st.one==1 && st.min==0 && st.max==1);assert(!vkdd_scan(129,d24,3).n);assert(!vkdd_scan(129,NULL,4).n);
 st=vkdd_scan(126,d32+3,12);assert(st.bad==3 && st.min==0 && st.max==0);
 for(int i=1;i<5;i++) {images[i]=image(1);images[i].w=images[i].h=3;images[i].img=(VkImage)(uintptr_t)i;images[i].usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT;images[i].serial=i;images[i].inited=1;images[i].f.bpb=4;images[i].aspect=VK_IMAGE_ASPECT_DEPTH_BIT|VK_IMAGE_ASPECT_STENCIL_BIT;table[i].t.serial=i;maps[i].im=&images[i];}
 images[1].f.vk=VK_FORMAT_D16_UNORM;images[1].f.bpb=2;images[2].f.vk=VK_FORMAT_D32_SFLOAT_S8_UINT;images[2].f.bpb=8;
 images[3]=images[2];images[3].serial=3; // Same VkImage through another texture/alias: copy only once.
 images[4].f.vk=VK_FORMAT_S8_UINT;images[4].aspect=VK_IMAGE_ASPECT_STENCIL_BIT;g_ntreg=5;
 vka_tex_dump_record((VkCommandBuffer)(uintptr_t)1,"3x3");assert(ncopies==2 && g_idump.n==2 && copies[0].imageSubresource.aspectMask==VK_IMAGE_ASPECT_DEPTH_BIT && copies[1].imageSubresource.aspectMask==VK_IMAGE_ASPECT_DEPTH_BIT);
 assert(g_idump.e[0].len==18 && g_idump.e[1].off==20 && g_idump.e[1].len==36 && buffer_bytes==56);
 wait_pending=1;vka_tex_dump_done((VkFence)(uintptr_t)1,argv[1]);assert(g_idump.n==2 && mapped && images[1].holds==1 && images[2].holds==1);
 wait_pending=0;vka_tex_dump_done((VkFence)(uintptr_t)1,argv[1]);assert(!images[1].holds && !images[2].holds);assert(!g_idump.n && !mapped && strstr(messages,"depth-only: 9 texels min 0 max 0 zero 9 one 0 nonfinite 0"));
 fail_create=1;vka_tex_dump_record((VkCommandBuffer)(uintptr_t)1,"3x3");assert(!g_idump.n && !mapped && !images[1].holds && !images[2].holds);fail_create=0;
 fail_allocate=1;vka_tex_dump_record((VkCommandBuffer)(uintptr_t)1,"3x3");assert(!g_idump.n && !mapped && !images[1].holds && !images[2].holds);fail_allocate=0;
 puts("depth copy routing, aspect sizes, alignment, aliases, scheduling and fenced statistics passed");return 0;
}
