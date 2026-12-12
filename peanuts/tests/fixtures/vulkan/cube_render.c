// Synthetic offscreen Vulkan test appended to the production view/pass functions.
// CPU Vulkan is sufficient; no game code or translated game shaders are used.
#include <math.h>
static VkDevice device;
static VkImage gpu_image;
static VkCommandBuffer g_cb;
static VkImageView views[128]; static unsigned nviews;
static struct { int n; } PC;
static struct { int on,classic,df,sf,swrite,nci,dloop,bc_full; uint32_t bc_x0,bc_y0,bc_x1,bc_y1; vka_img *cim[8]; uint32_t clv[8],cl0[8],cnl_ci[8]; } R;
static int g_rcg_open, condition_ends;
// Record the extension command: the real close helper must end a condition inside its render pass.
static void vka_rcg_cmd(VkCommandBuffer cb,uint32_t offset,int end) {
 assert(cb==g_cb && R.on && g_rcg_open && offset==0 && end==1);condition_ends++;
}
static int g_zlog_pass,vka_gp_active;static uint64_t vka_n_rp,vka_n_sbar,vka_disp_cleared;
static _Atomic VkCommandBuffer vka_disp_pend;
static struct { PFN_vkCmdPipelineBarrier vkCmdPipelineBarrier; PFN_vkCmdEndRendering vkCmdEndRendering; PFN_vkCmdEndRenderPass vkCmdEndRenderPass; } vk;
#define vka_barrier_stages(cb,s,a,d,b) vka_barrier_stages_at(cb,s,a,d,b,__FILE__,__LINE__)
static void pc_flush(void) {}
static void vka_oq_pass_end(void) {}
static int zlog_room(void) { return 0; }
static void vka_gp_mark(VkCommandBuffer cb,const char *file,int line) { (void)cb;(void)file;(void)line; }
static void vka_xp_ts(VkCommandBuffer cb,int bits) { (void)cb;(void)bits; }
static void bcrt_flush(void) {}
static void ub_flush(void) {}
static void vka_tf_flush(VkCommandBuffer cb) { (void)cb; }
static void vka_tex_feedback(vka_img **im,uint32_t *lv,int n) { (void)im;(void)lv;g_nfb=n; }
static int vka_nan_on(void) { return 0; }
static void vka_nan_pass(VkCommandBuffer cb,vka_img **im,uint32_t *lv,uint32_t *ly,int n) { (void)cb;(void)im;(void)lv;(void)ly;(void)n; }
static void vka_barrier_at(VkCommandBuffer cb,const char *file,int line) { (void)cb;(void)file;(void)line;assert(0); }
// These fixtures have no compressed aliases; a pass ending must not queue one.
static void vka_tex_bc_sync_queue_full(vka_img *im) { (void)im; assert(0); }
static void vka_tex_bc_sync_queue_rect(vka_img *im,uint32_t lv,uint32_t layer,uint32_t layers,uint32_t x,uint32_t y,uint32_t w,uint32_t h) { (void)im;(void)lv;(void)layer;(void)layers;(void)x;(void)y;(void)w;(void)h;assert(0); }
PRODUCTION_BARRIER
PRODUCTION_PASS_END
#define OK(call) do { VkResult result_=(call);if(result_!=VK_SUCCESS) {fprintf(stderr,"%s: %d\n",#call,result_);abort();} } while(0)
static uint32_t memory_type(VkPhysicalDevice pd,uint32_t bits,VkMemoryPropertyFlags flags) {
 VkPhysicalDeviceMemoryProperties p;vkGetPhysicalDeviceMemoryProperties(pd,&p);
 for(uint32_t i=0;i<p.memoryTypeCount;i++) if((bits&(1u<<i)) && (p.memoryTypes[i].propertyFlags&flags)==flags) return i;
 abort();
}
static VkImageView gpu_view(const VkImageViewCreateInfo *in) {
 assert(nviews<128);VkImageViewCreateInfo ci=*in;ci.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO;ci.image=gpu_image;
 OK(vkCreateImageView(device,&ci,NULL,&views[nviews]));return views[nviews++];
}
static VkBuffer buffer(VkPhysicalDevice pd,VkDeviceSize bytes,VkDeviceMemory *mem,void **mapping) {
 VkBuffer b;VkBufferCreateInfo ci={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=bytes,.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT};
 OK(vkCreateBuffer(device,&ci,NULL,&b));VkMemoryRequirements req;vkGetBufferMemoryRequirements(device,b,&req);
 VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=memory_type(pd,req.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)};
 OK(vkAllocateMemory(device,&ai,NULL,mem));OK(vkBindBufferMemory(device,b,*mem,0));OK(vkMapMemory(device,*mem,0,VK_WHOLE_SIZE,0,mapping));return b;
}
static VkPipeline pipeline(const char *path,VkPipelineLayout layout) {
 FILE *f=fopen(path,"rb");assert(f);assert(!fseek(f,0,SEEK_END));long n=ftell(f);assert(n>0 && !(n%4));rewind(f);uint32_t *words=malloc((size_t)n);assert(words && fread(words,1,(size_t)n,f)==(size_t)n);fclose(f);
 VkShaderModuleCreateInfo sm={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=(size_t)n,.pCode=words};VkShaderModule module;OK(vkCreateShaderModule(device,&sm,NULL,&module));free(words);
 VkComputePipelineCreateInfo pc={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=module,.pName="main"},.layout=layout};
 VkPipeline result;OK(vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&pc,NULL,&result));vkDestroyShaderModule(device,module,NULL);return result;
}
static void begin(void) {VkCommandBufferBeginInfo ci={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};OK(vkBeginCommandBuffer(g_cb,&ci));}
static void submit(VkQueue q) {OK(vkEndCommandBuffer(g_cb));VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&g_cb};OK(vkQueueSubmit(q,1,&si,VK_NULL_HANDLE));OK(vkQueueWaitIdle(q));OK(vkResetCommandBuffer(g_cb,0));}
static VkClearColorValue color(unsigned face,unsigned cube,unsigned mip) {
 VkClearColorValue c={.float32={(face&1)?1:0,(face&2)?1:0,(face&4)?1:0,cube?1:0}};
 if(mip&1) c.float32[0]=1-c.float32[0];return c;
}
int main(int argc,char **argv) {
 assert(argc==3);VkInstance instance;VkApplicationInfo ai={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_3};VkInstanceCreateInfo ici={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&ai};
 VkResult ir=vkCreateInstance(&ici,NULL,&instance);if(ir!=VK_SUCCESS) return 77;
 uint32_t np=1;VkPhysicalDevice pd;if(vkEnumeratePhysicalDevices(instance,&np,&pd)<0 || !np) return 77;
 VkPhysicalDeviceProperties props;vkGetPhysicalDeviceProperties(pd,&props);if(props.apiVersion<VK_API_VERSION_1_3) return 77;
 VkPhysicalDeviceVulkan13Features avail13={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};VkPhysicalDeviceFeatures2 avail={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,.pNext=&avail13};vkGetPhysicalDeviceFeatures2(pd,&avail);
 if(!avail13.dynamicRendering || !avail.features.imageCubeArray) return 77;
 uint32_t nq=0;vkGetPhysicalDeviceQueueFamilyProperties(pd,&nq,NULL);VkQueueFamilyProperties *qp=calloc(nq,sizeof *qp);vkGetPhysicalDeviceQueueFamilyProperties(pd,&nq,qp);uint32_t qf=0;
 while(qf<nq && (qp[qf].queueFlags&(VK_QUEUE_GRAPHICS_BIT|VK_QUEUE_COMPUTE_BIT))!=(VK_QUEUE_GRAPHICS_BIT|VK_QUEUE_COMPUTE_BIT)) qf++;free(qp);assert(qf<nq);
 float priority=1;VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=qf,.queueCount=1,.pQueuePriorities=&priority};
 VkPhysicalDeviceVulkan13Features f13={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES,.dynamicRendering=VK_TRUE};VkPhysicalDeviceFeatures features={.imageCubeArray=VK_TRUE};
 VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.pNext=&f13,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi,.pEnabledFeatures=&features};OK(vkCreateDevice(pd,&di,NULL,&device));VkQueue queue;vkGetDeviceQueue(device,qf,0,&queue);
 vk.vkCmdPipelineBarrier=vkCmdPipelineBarrier;vk.vkCmdEndRendering=vkCmdEndRendering;vk.vkCmdEndRenderPass=vkCmdEndRenderPass;
 VkImageCreateInfo ii={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.flags=VK_IMAGE_CREATE_CUBE_COMPATIBLE_BIT,.imageType=VK_IMAGE_TYPE_2D,.format=VK_FORMAT_B8G8R8A8_UNORM,.extent={64,64,1},.mipLevels=7,.arrayLayers=12,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT};
 OK(vkCreateImage(device,&ii,NULL,&gpu_image));VkMemoryRequirements req;vkGetImageMemoryRequirements(device,gpu_image,&req);VkDeviceMemory image_mem;
 VkMemoryAllocateInfo mi={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=memory_type(pd,req.memoryTypeBits,0)};OK(vkAllocateMemory(device,&mi,NULL,&image_mem));OK(vkBindImageMemory(device,gpu_image,image_mem,0));
 VkCommandPool pool;VkCommandPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT,.queueFamilyIndex=qf};OK(vkCreateCommandPool(device,&pi,NULL,&pool));
 VkCommandBufferAllocateInfo ca={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};OK(vkAllocateCommandBuffers(device,&ca,&g_cb));
 VkDeviceMemory read_mem,out_mem;uint8_t *read;float *output;VkBuffer rb=buffer(pd,12*7*4,&read_mem,(void **)&read),ob=buffer(pd,12*4*sizeof(float),&out_mem,(void **)&output);
 view_sink=gpu_view;vka_img im=image(12);begin();
 VkImageMemoryBarrier init={.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT,.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED,.newLayout=VK_IMAGE_LAYOUT_GENERAL,.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.image=gpu_image,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,7,0,12}};
 vkCmdPipelineBarrier(g_cb,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,NULL,0,NULL,1,&init);
 for(unsigned mip=0;mip<7;mip++) for(unsigned layer=0;layer<12;layer++) {
  treg_ent e=entry(NVN_TEXTURE_TARGET_2D,layer,1);e.v.set_levels=1;e.v.base_level=mip;e.v.nlevels=1;
  VkImageView face=view_of(&e,&im,VK_IMAGE_VIEW_TYPE_2D,0,0,0,NULL);assert(face);
  VkRenderingAttachmentInfo attachment=PRODUCTION_ATTACHMENT;
  attachment.imageView=face;attachment.clearValue.color=color(layer%6,layer/6,mip);
  VkRenderingInfo ri={.sType=VK_STRUCTURE_TYPE_RENDERING_INFO,.renderArea={{0,0},{64u>>mip,64u>>mip}},.layerCount=1,.colorAttachmentCount=1,.pColorAttachments=&attachment};
  attachment.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR;vkCmdBeginRendering(g_cb,&ri);R.on=1;g_rcg_open=1;vka_rp_end();
  assert(!g_rcg_open && condition_ends==(int)(mip*12+layer+1));
  // Open again with the host's LOAD/STORE policy; no draw or clear may discard it.
  attachment.loadOp=VK_ATTACHMENT_LOAD_OP_LOAD;vkCmdBeginRendering(g_cb,&ri);R.on=1;vka_rp_end();
  assert(condition_ends==(int)(mip*12+layer+1)); // No open condition: no extra extension command.
  VkBufferImageCopy cp={.bufferOffset=(mip*12+layer)*4,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,mip,layer,1},.imageExtent={1,1,1}};
  vkCmdCopyImageToBuffer(g_cb,gpu_image,VK_IMAGE_LAYOUT_GENERAL,rb,1,&cp);
 }
 VkMemoryBarrier host={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(g_cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,NULL,0,NULL);submit(queue);
 for(unsigned mip=0;mip<7;mip++) for(unsigned layer=0;layer<12;layer++) {
  VkClearColorValue c=color(layer%6,layer/6,mip);uint8_t *p=read+4*(12*mip+layer);
  assert(p[0]==255*c.float32[2] && p[1]==255*c.float32[1] && p[2]==255*c.float32[0] && p[3]==255*c.float32[3]);
 }
 VkDescriptorSetLayoutBinding bindings[]={{.binding=0,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT},{.binding=261,.descriptorType=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT}};
 VkDescriptorSetLayoutCreateInfo li={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=2,.pBindings=bindings};VkDescriptorSetLayout set_layout;OK(vkCreateDescriptorSetLayout(device,&li,NULL,&set_layout));
 VkPipelineLayoutCreateInfo pli={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&set_layout};VkPipelineLayout layout;OK(vkCreatePipelineLayout(device,&pli,NULL,&layout));
 VkPipeline pipelines[]={pipeline(argv[1],layout),pipeline(argv[2],layout)};
 VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1},{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1}};VkDescriptorPoolCreateInfo dpi={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=2,.pPoolSizes=sizes};VkDescriptorPool dpool;OK(vkCreateDescriptorPool(device,&dpi,NULL,&dpool));
 VkDescriptorSetAllocateInfo dai={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=dpool,.descriptorSetCount=1,.pSetLayouts=&set_layout};VkDescriptorSet set;OK(vkAllocateDescriptorSets(device,&dai,&set));
 VkSamplerCreateInfo si={.sType=VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO,.magFilter=VK_FILTER_NEAREST,.minFilter=VK_FILTER_NEAREST,.mipmapMode=VK_SAMPLER_MIPMAP_MODE_NEAREST,.addressModeU=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.addressModeV=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.maxLod=6};VkSampler sampler;OK(vkCreateSampler(device,&si,NULL,&sampler));
 for(int mode=0;mode<3;mode++) {
  treg_ent e=entry(mode?NVN_TEXTURE_TARGET_CUBEMAP_ARRAY:NVN_TEXTURE_TARGET_CUBEMAP,0,mode==2?2:1);
  VkImageView view=view_of(&e,&im,dim_view_type(3|(mode?DMSH_VK_DIM_ARRAY:0)),0,0,0,NULL);assert(view);
  VkDescriptorBufferInfo bi={ob,0,VK_WHOLE_SIZE};VkDescriptorImageInfo ti={sampler,view,VK_IMAGE_LAYOUT_GENERAL};
  VkWriteDescriptorSet writes[]={{.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=set,.dstBinding=0,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&bi},{.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=set,.dstBinding=261,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,.pImageInfo=&ti}};vkUpdateDescriptorSets(device,2,writes,0,NULL);
  begin();vkCmdBindPipeline(g_cb,VK_PIPELINE_BIND_POINT_COMPUTE,pipelines[mode?1:0]);vkCmdBindDescriptorSets(g_cb,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,NULL);vkCmdDispatch(g_cb,mode==2?12:6,1,1);
  host.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT;vkCmdPipelineBarrier(g_cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,NULL,0,NULL);submit(queue);
  for(unsigned i=0;i<(mode==2?12u:6u);i++) {VkClearColorValue c=color(i%6,i/6,0);for(int k=0;k<4;k++) assert(fabsf(output[4*i+k]-c.float32[k])<0.001f);}
 }
 printf("offscreen Vulkan %s: 12 faces x 7 mip levels preserved across 168 passes; cube and cube-array samples at binding 261 passed\n",props.deviceName);
 vkDestroySampler(device,sampler,NULL);vkDestroyDescriptorPool(device,dpool,NULL);for(int i=0;i<2;i++) vkDestroyPipeline(device,pipelines[i],NULL);vkDestroyPipelineLayout(device,layout,NULL);vkDestroyDescriptorSetLayout(device,set_layout,NULL);
 for(unsigned i=0;i<nviews;i++) vkDestroyImageView(device,views[i],NULL);vkDestroyCommandPool(device,pool,NULL);vkDestroyBuffer(device,rb,NULL);vkDestroyBuffer(device,ob,NULL);vkUnmapMemory(device,read_mem);vkUnmapMemory(device,out_mem);vkFreeMemory(device,read_mem,NULL);vkFreeMemory(device,out_mem,NULL);vkDestroyImage(device,gpu_image,NULL);vkFreeMemory(device,image_mem,NULL);vkDestroyDevice(device,NULL);vkDestroyInstance(instance,NULL);return 0;
}
