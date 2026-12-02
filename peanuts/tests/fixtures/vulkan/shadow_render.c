#include "vka_depthdump.h"
// Synthetic depth-only rasterization and comparison through production view/sampler/pass code.
static VkShaderModule module(const char *path) {
 FILE *f=fopen(path,"rb");assert(f);fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);uint32_t *words=malloc(n);assert(fread(words,1,n,f)==(size_t)n);fclose(f);
 VkShaderModuleCreateInfo ci={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=n,.pCode=words};VkShaderModule m;OK(vkCreateShaderModule(device,&ci,NULL,&m));free(words);return m;
}
static VkPipeline raster(VkShaderModule vertex,VkPipelineLayout layout,VkFormat format) {
 VkPipelineShaderStageCreateInfo vs={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=vertex,.pName="main"};
 VkPipelineVertexInputStateCreateInfo vi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
 VkPipelineInputAssemblyStateCreateInfo ia={.sType=VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
 VkPipelineViewportStateCreateInfo vp={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,.viewportCount=1,.scissorCount=1};
 VkPipelineRasterizationStateCreateInfo rs={.sType=VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,.polygonMode=VK_POLYGON_MODE_FILL,.lineWidth=1};
 VkPipelineMultisampleStateCreateInfo ms={.sType=VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};
 VkPipelineDepthStencilStateCreateInfo ds={.sType=VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO,.depthTestEnable=VK_TRUE,.depthWriteEnable=VK_TRUE,.depthCompareOp=VK_COMPARE_OP_LESS};
 VkPipelineColorBlendStateCreateInfo cb={.sType=VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO};
 VkDynamicState states[]={VK_DYNAMIC_STATE_VIEWPORT,VK_DYNAMIC_STATE_SCISSOR};VkPipelineDynamicStateCreateInfo dyn={.sType=VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO,.dynamicStateCount=2,.pDynamicStates=states};
 VkPipelineRenderingCreateInfo ri={.sType=VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO,.depthAttachmentFormat=format};
 VkGraphicsPipelineCreateInfo ci={.sType=VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,.pNext=&ri,.stageCount=1,.pStages=&vs,.pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vp,.pRasterizationState=&rs,.pMultisampleState=&ms,.pDepthStencilState=&ds,.pColorBlendState=&cb,.pDynamicState=&dyn,.layout=layout};
 VkPipeline p;OK(vkCreateGraphicsPipelines(device,VK_NULL_HANDLE,1,&ci,NULL,&p));return p;
}
static float comparison(unsigned op,float depth) {
 switch(op) {case 0:return 0;case 1:return .5f<depth;case 2:return .5f==depth;case 3:return .5f<=depth;case 4:return .5f>depth;case 5:return .5f!=depth;case 6:return .5f>=depth;default:return 1;}
}
static VkSamplerCreateInfo sampler_info;
static VkResult create_sampler(VkDevice d,const VkSamplerCreateInfo *ci,const VkAllocationCallbacks *a,VkSampler *s) {sampler_info=*ci;return vkCreateSampler(d,ci,a,s);}
int main(int argc,char **argv) {
 assert(argc==3);VkInstance instance;VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_3};VkInstanceCreateInfo ici={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app};
 if(vkCreateInstance(&ici,NULL,&instance)) return 77;uint32_t np=1;VkPhysicalDevice pd;if(vkEnumeratePhysicalDevices(instance,&np,&pd)<0 || !np) return 77;
 vkGetPhysicalDeviceProperties(pd,&V.props);if(V.props.apiVersion<VK_API_VERSION_1_3) return 77;
 uint32_t nq=0;vkGetPhysicalDeviceQueueFamilyProperties(pd,&nq,NULL);VkQueueFamilyProperties *qp=calloc(nq,sizeof *qp);vkGetPhysicalDeviceQueueFamilyProperties(pd,&nq,qp);uint32_t qf=0;
 while(qf<nq && (qp[qf].queueFlags&(VK_QUEUE_GRAPHICS_BIT|VK_QUEUE_COMPUTE_BIT))!=(VK_QUEUE_GRAPHICS_BIT|VK_QUEUE_COMPUTE_BIT)) qf++;free(qp);assert(qf<nq);
 float priority=1;VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=qf,.queueCount=1,.pQueuePriorities=&priority};
 VkPhysicalDeviceVulkan13Features f13={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES,.dynamicRendering=VK_TRUE};VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.pNext=&f13,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi};
 OK(vkCreateDevice(pd,&di,NULL,&device));V.dev=device;VkQueue queue;vkGetDeviceQueue(device,qf,0,&queue);
 vk.vkCreateSampler=create_sampler;vk.vkCmdPipelineBarrier=vkCmdPipelineBarrier;vk.vkCmdEndRendering=vkCmdEndRendering;vk.vkCmdEndRenderPass=vkCmdEndRenderPass;
 VkCommandPool pool;VkCommandPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT,.queueFamilyIndex=qf};OK(vkCreateCommandPool(device,&pi,NULL,&pool));
 VkCommandBufferAllocateInfo cai={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};OK(vkAllocateCommandBuffers(device,&cai,&g_cb));
 VkPushConstantRange pc={VK_SHADER_STAGE_VERTEX_BIT,0,4};VkPipelineLayoutCreateInfo rli={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.pushConstantRangeCount=1,.pPushConstantRanges=&pc};VkPipelineLayout rl;OK(vkCreatePipelineLayout(device,&rli,NULL,&rl));VkShaderModule vertex=module(argv[1]);
 VkDescriptorSetLayoutBinding bs[]={{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,NULL},{261,VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1,VK_SHADER_STAGE_COMPUTE_BIT,NULL}};
 VkDescriptorSetLayoutCreateInfo slci={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=2,.pBindings=bs};VkDescriptorSetLayout sl;OK(vkCreateDescriptorSetLayout(device,&slci,NULL,&sl));
 VkPipelineLayoutCreateInfo li={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&sl};VkPipelineLayout layout;OK(vkCreatePipelineLayout(device,&li,NULL,&layout));VkPipeline compute=pipeline(argv[2],layout);
 VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1},{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1}};VkDescriptorPoolCreateInfo dpci={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=2,.pPoolSizes=sizes};VkDescriptorPool dp;OK(vkCreateDescriptorPool(device,&dpci,NULL,&dp));
 VkDescriptorSetAllocateInfo sai={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=dp,.descriptorSetCount=1,.pSetLayouts=&sl};VkDescriptorSet set;OK(vkAllocateDescriptorSets(device,&sai,&set));
 VkDeviceMemory outmem,readmem;float *out;uint32_t *read;VkBuffer ob=buffer(pd,16,&outmem,(void**)&out),rb=buffer(pd,160,&readmem,(void**)&read);
 view_sink=gpu_view;
 const VkFormat formats[]={VK_FORMAT_D24_UNORM_S8_UINT,VK_FORMAT_D32_SFLOAT};
 for(unsigned fmt=0;fmt<2;fmt++) {
  VkFormat format=formats[fmt];VkFormatProperties fp;vkGetPhysicalDeviceFormatProperties(pd,format,&fp);assert((fp.optimalTilingFeatures&(VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT|VK_FORMAT_FEATURE_DEPTH_STENCIL_ATTACHMENT_BIT))==(VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT|VK_FORMAT_FEATURE_DEPTH_STENCIL_ATTACHMENT_BIT));
  VkImageCreateInfo ii={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,.format=format,.extent={8,4,1},.mipLevels=2,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT|VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT};OK(vkCreateImage(device,&ii,NULL,&gpu_image));
  VkMemoryRequirements req;vkGetImageMemoryRequirements(device,gpu_image,&req);VkDeviceMemory mem;VkMemoryAllocateInfo mi={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=memory_type(pd,req.memoryTypeBits,0)};OK(vkAllocateMemory(device,&mi,NULL,&mem));OK(vkBindImageMemory(device,gpu_image,mem,0));
  VkPipeline rp=raster(vertex,rl,format);vka_img im=image(1);im.w=8;im.h=4;im.levels=2;im.aspect=VK_IMAGE_ASPECT_DEPTH_BIT|(fmt==0?VK_IMAGE_ASPECT_STENCIL_BIT:0);im.f=(vka_fmt){format,format,fmt==0?5:3,0,4,1,1};
  begin();VkImageMemoryBarrier init={.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT,.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED,.newLayout=VK_IMAGE_LAYOUT_GENERAL,.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.image=gpu_image,.subresourceRange={im.aspect,0,2,0,1}};vkCmdPipelineBarrier(g_cb,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,NULL,0,NULL,1,&init);
  for(unsigned mip=0;mip<2;mip++) {
   treg_ent e=entry(NVN_TEXTURE_TARGET_2D,0,1);e.v.set_levels=1;e.v.base_level=mip;e.v.nlevels=1;
   VkImageView v=view_of(&e,&im,VK_IMAGE_VIEW_TYPE_2D,0,format,1,NULL);assert(v);
   VkRenderingAttachmentInfo da=PRODUCTION_DEPTH_ATTACHMENT;da.imageView=v;da.clearValue.depthStencil.depth=1;
   VkRenderingInfo ri={.sType=VK_STRUCTURE_TYPE_RENDERING_INFO,.renderArea={{0,0},{8u>>mip,4u>>mip}},.layerCount=1,.pDepthAttachment=&da};
   da.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR;vkCmdBeginRendering(g_cb,&ri);R.on=1;R.df=format;vkCmdBindPipeline(g_cb,VK_PIPELINE_BIND_POINT_GRAPHICS,rp);
   VkViewport vp={0,0,8u>>mip,4u>>mip,0,1};vkCmdSetViewport(g_cb,0,1,&vp);
   for(unsigned half=0;half<2;half++) {VkRect2D sc={{(int32_t)(half*(4u>>mip)),0},{4u>>mip,4u>>mip}};vkCmdSetScissor(g_cb,0,1,&sc);float z=half?.75f:.25f;vkCmdPushConstants(g_cb,rl,VK_SHADER_STAGE_VERTEX_BIT,0,4,&z);vkCmdDraw(g_cb,3,1,0,0);}
   vka_rp_end();da.loadOp=VK_ATTACHMENT_LOAD_OP_LOAD;vkCmdBeginRendering(g_cb,&ri);R.on=1;vka_rp_end();
  }
  VkBufferImageCopy copies[]={{.imageSubresource={VK_IMAGE_ASPECT_DEPTH_BIT,0,0,1},.imageExtent={8,4,1}},{.bufferOffset=128,.imageSubresource={VK_IMAGE_ASPECT_DEPTH_BIT,1,0,1},.imageExtent={4,2,1}}};vkCmdCopyImageToBuffer(g_cb,gpu_image,VK_IMAGE_LAYOUT_GENERAL,rb,2,copies);
  VkMemoryBarrier host={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT|VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(g_cb,VK_PIPELINE_STAGE_TRANSFER_BIT|VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,NULL,0,NULL);submit(queue);
  vkdd_stats summary=vkdd_scan(format,read,160);assert(summary.n==40 && !summary.zero && !summary.one && !summary.bad && fabs(summary.min-.25)<1e-5 && fabs(summary.max-.75)<1e-5);
  for(unsigned mip=0;mip<2;mip++) for(unsigned y=0;y<(4u>>mip);y++) for(unsigned x=0;x<(8u>>mip);x++) {unsigned index=(mip?32:0)+y*(8u>>mip)+x;float z;if(fmt==0)z=(read[index]&0xffffff)/16777215.f;else memcpy(&z,&read[index],4);assert(fabsf(z-(x<(4u>>mip)?.25f:.75f))<1e-5f);}
  for(unsigned alias=0;alias<2;alias++) {
   vka_img sampled_im=im;sampled_im.lvk=alias; // A level-child alias uses its parent's image, mapping logical mip 0 to physical mip 1.
   treg_ent e=entry(NVN_TEXTURE_TARGET_2D,0,1);e.v.set_levels=1;e.v.nlevels=1;
   VkImageView sampled=view_of(&e,&sampled_im,VK_IMAGE_VIEW_TYPE_2D,0,format,1,NULL);assert(sampled && made.subresourceRange.baseMipLevel==alias && made.subresourceRange.aspectMask==VK_IMAGE_ASPECT_DEPTH_BIT);
   if(fmt==0) {e.v.set_dsmode=1;e.v.dsmode=1;assert(view_of(&e,&sampled_im,VK_IMAGE_VIEW_TYPE_2D,0,format,1,NULL) && made.subresourceRange.aspectMask==VK_IMAGE_ASPECT_STENCIL_BIT);e.v.dsmode=0;}
   for(unsigned linear=0;linear<2;linear++) for(unsigned op=0;op<8;op++) {
    samp_par p={.minf=linear?NVN_MIN_FILTER_LINEAR:NVN_MIN_FILTER_NEAREST,.magf=linear?NVN_MAG_FILTER_LINEAR:NVN_MAG_FILTER_NEAREST,.ws=NVN_WRAP_MODE_CLAMP_TO_BORDER,.wt=NVN_WRAP_MODE_CLAMP_TO_EDGE,.wr=NVN_WRAP_MODE_CLAMP_TO_EDGE,.cmp_mode=NVN_COMPARE_MODE_COMPARE_R_TO_TEXTURE,.cmp_func=op+1,.aniso=1,.border={1,1,1,1}};
    int before=g_nsamp;VkSampler smp=sampler_of(&p);assert(smp && sampler_of(&p)==smp);
    if(g_nsamp>before)assert(sampler_info.compareEnable && sampler_info.compareOp==op && sampler_info.magFilter==(linear?VK_FILTER_LINEAR:VK_FILTER_NEAREST));
    samp_par off=p;off.cmp_mode=NVN_COMPARE_MODE_NONE;before=g_nsamp;VkSampler plain=sampler_of(&off);assert(plain && plain!=smp);if(g_nsamp>before)assert(!sampler_info.compareEnable);
    VkDescriptorImageInfo imageinfo={smp,sampled,VK_IMAGE_LAYOUT_GENERAL};VkDescriptorBufferInfo binfo={ob,0,16};VkWriteDescriptorSet writes[]={{.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=set,.dstBinding=0,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&binfo},{.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=set,.dstBinding=261,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,.pImageInfo=&imageinfo}};vkUpdateDescriptorSets(device,2,writes,0,NULL);
    begin();vkCmdBindPipeline(g_cb,VK_PIPELINE_BIND_POINT_COMPUTE,compute);vkCmdBindDescriptorSets(g_cb,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,NULL);vkCmdDispatch(g_cb,4,1,1);vkCmdPipelineBarrier(g_cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,NULL,0,NULL);submit(queue);
    float low=comparison(op,.25f),high=comparison(op,.75f),expected[]={low,linear?(low+high)/2:high,high,comparison(op,1)};
    for(unsigned i=0;i<4;i++) {if(fabsf(out[i]-expected[i])>1e-5f)fprintf(stderr,"format %u alias %u linear %u op %u sample %u: %g expected %g\n",format,alias,linear,op,i,out[i],expected[i]);assert(fabsf(out[i]-expected[i])<1e-5f);}
   }
  }
  for(unsigned i=0;i<nviews;i++)vkDestroyImageView(device,views[i],NULL);nviews=0;vkDestroyPipeline(device,rp,NULL);vkDestroyImage(device,gpu_image,NULL);vkFreeMemory(device,mem,NULL);
 }
 printf("offscreen %s: D24S8/D32 raster depth, LOAD/STORE, mip aliases, 8 comparison ops, nearest/PCF and border passed (256 samples)\n",V.props.deviceName);
 for(int i=0;i<g_nsamp;i++)vkDestroySampler(device,g_samp[i].s,NULL);free(g_samp);
 vkDestroyBuffer(device,ob,NULL);vkFreeMemory(device,outmem,NULL);vkDestroyBuffer(device,rb,NULL);vkFreeMemory(device,readmem,NULL);vkDestroyPipeline(device,compute,NULL);vkDestroyShaderModule(device,vertex,NULL);vkDestroyPipelineLayout(device,rl,NULL);vkDestroyPipelineLayout(device,layout,NULL);vkDestroyDescriptorPool(device,dp,NULL);vkDestroyDescriptorSetLayout(device,sl,NULL);vkDestroyCommandPool(device,pool,NULL);vkDestroyDevice(device,NULL);vkDestroyInstance(instance,NULL);return 0;
}
