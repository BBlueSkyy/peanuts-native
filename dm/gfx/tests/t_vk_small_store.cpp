// Optional Vulkan 1.3 execution harness for test_vk_small_store.py. No narrow integer or storage features are enabled.
#include <vulkan/vulkan.h>
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>
static unsigned errors;
static void check(VkResult r) { if (r) { std::fprintf(stderr, "VkResult %d\n", r); std::exit(1); } }
static VKAPI_ATTR VkBool32 VKAPI_CALL message(VkDebugUtilsMessageSeverityFlagBitsEXT severity, VkDebugUtilsMessageTypeFlagsEXT,
                                            const VkDebugUtilsMessengerCallbackDataEXT *d, void *) {
    if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT) { ++errors; std::fprintf(stderr, "%s\n", d->pMessage); }
    return VK_FALSE;
}

// A window's storage view exists before presentation retains it. Also exercise extended use through R32_UINT
// on an sRGB image, where the image's own format has no storage feature. Promotion copies preserve every tested texel.
static void image_tests(VkPhysicalDevice pd, VkDevice device, VkQueue queue, VkCommandBuffer cb, VkBuffer buffer, void *mapped) {
    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp);
    for (VkFormat format : {VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_R8G8B8A8_SRGB}) {
        VkFormatProperties fp, raw; vkGetPhysicalDeviceFormatProperties(pd, format, &fp); vkGetPhysicalDeviceFormatProperties(pd, VK_FORMAT_R32_UINT, &raw);
        assert(raw.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT);
        const bool extended = !(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT);
        VkFormat formats[]{format, VK_FORMAT_R32_UINT};
        VkImageFormatListCreateInfo list{VK_STRUCTURE_TYPE_IMAGE_FORMAT_LIST_CREATE_INFO}; list.viewFormatCount = 2; list.pViewFormats = formats;
        VkImage images[2]; VkDeviceMemory memory[2]; VkImageView sampled = VK_NULL_HANDLE, storage = VK_NULL_HANDLE;
        const VkImageUsageFlags basic = VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;
        for (int i = 0; i < 2; ++i) {
            const VkImageUsageFlags usage = basic | (i ? VK_IMAGE_USAGE_STORAGE_BIT : 0);
            const VkImageCreateFlags flags = VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT | (i && extended ? VK_IMAGE_CREATE_EXTENDED_USAGE_BIT : 0);
            VkImageFormatProperties limits; check(vkGetPhysicalDeviceImageFormatProperties(pd, format, VK_IMAGE_TYPE_2D, VK_IMAGE_TILING_OPTIMAL, usage, flags, &limits));
            assert(limits.maxExtent.width >= 1920 && limits.maxExtent.height >= 1080);
            VkImageCreateInfo ci{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO}; ci.pNext = &list; ci.flags = flags; ci.imageType = VK_IMAGE_TYPE_2D; ci.format = format;
            ci.extent = {1920, 1080, 1}; ci.mipLevels = ci.arrayLayers = 1; ci.samples = VK_SAMPLE_COUNT_1_BIT; ci.tiling = VK_IMAGE_TILING_OPTIMAL; ci.usage = usage;
            check(vkCreateImage(device, &ci, nullptr, &images[i])); VkMemoryRequirements req; vkGetImageMemoryRequirements(device, images[i], &req);
            uint32_t type = 0; while (type < mp.memoryTypeCount && !(req.memoryTypeBits & (1u << type))) ++type; assert(type < mp.memoryTypeCount);
            VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; ai.allocationSize = req.size; ai.memoryTypeIndex = type;
            check(vkAllocateMemory(device, &ai, nullptr, &memory[i])); check(vkBindImageMemory(device, images[i], memory[i], 0));
        }
        VkImageViewUsageCreateInfo vu{VK_STRUCTURE_TYPE_IMAGE_VIEW_USAGE_CREATE_INFO}; vu.usage = basic;
        VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO}; vi.pNext = &vu; vi.image = images[1]; vi.viewType = VK_IMAGE_VIEW_TYPE_2D; vi.format = format;
        vi.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}; check(vkCreateImageView(device, &vi, nullptr, &sampled));
        vu.usage = VK_IMAGE_USAGE_STORAGE_BIT; vi.format = VK_FORMAT_R32_UINT; check(vkCreateImageView(device, &vi, nullptr, &storage));
        check(vkResetCommandBuffer(cb, 0)); VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; check(vkBeginCommandBuffer(cb, &begin));
        VkImageMemoryBarrier ib[2]{};
        for (int i = 0; i < 2; ++i) { ib[i].sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER; ib[i].dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
            ib[i].newLayout = VK_IMAGE_LAYOUT_GENERAL; ib[i].srcQueueFamilyIndex = ib[i].dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
            ib[i].image = images[i]; ib[i].subresourceRange = vi.subresourceRange; }
        vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, nullptr, 0, nullptr, 2, ib);
        VkClearColorValue color{}; color.float32[0] = color.float32[2] = color.float32[3] = 1;
        vkCmdClearColorImage(cb, images[0], VK_IMAGE_LAYOUT_GENERAL, &color, 1, &vi.subresourceRange);
        VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; mb.srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT; mb.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
        vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 1, &mb, 0, nullptr, 0, nullptr);
        VkImageCopy copy{}; copy.srcSubresource = copy.dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}; copy.extent = {1920, 1080, 1};
        vkCmdCopyImage(cb, images[0], VK_IMAGE_LAYOUT_GENERAL, images[1], VK_IMAGE_LAYOUT_GENERAL, 1, &copy);
        vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 1, &mb, 0, nullptr, 0, nullptr);
        VkBufferImageCopy read{}; read.imageSubresource = copy.dstSubresource; read.imageExtent = {2, 2, 1};
        vkCmdCopyImageToBuffer(cb, images[1], VK_IMAGE_LAYOUT_GENERAL, buffer, 1, &read);
        mb.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT; mb.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, nullptr, 0, nullptr); check(vkEndCommandBuffer(cb));
        VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO}; submit.commandBufferCount = 1; submit.pCommandBuffers = &cb;
        VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; VkFence fence; check(vkCreateFence(device, &fi, nullptr, &fence));
        check(vkQueueSubmit(queue, 1, &submit, fence)); check(vkWaitForFences(device, 1, &fence, VK_TRUE, 10000000000ull));
        for (int i = 0; i < 4; ++i) assert(static_cast<uint32_t *>(mapped)[i] == 0xffff00ff);
        vkDestroyFence(device, fence, nullptr); vkDestroyImageView(device, sampled, nullptr); vkDestroyImageView(device, storage, nullptr);
        for (int i = 0; i < 2; ++i) { vkDestroyImage(device, images[i], nullptr); vkFreeMemory(device, memory[i], nullptr); }
        std::printf("PASS: 1920x1080 format %d storage view, extended usage %s, promotion content/synchronization\n", format, extended ? "yes" : "no");
    }
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const char *layer = "VK_LAYER_KHRONOS_validation", *debug_ext = VK_EXT_DEBUG_UTILS_EXTENSION_NAME;
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO}; app.apiVersion = VK_API_VERSION_1_3;
    VkDebugUtilsMessengerCreateInfoEXT dbg{VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT};
    dbg.messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT; dbg.messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT; dbg.pfnUserCallback = message;
    VkValidationFeatureEnableEXT sync = VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT;
    VkValidationFeaturesEXT validation{VK_STRUCTURE_TYPE_VALIDATION_FEATURES_EXT}; validation.pNext = &dbg;
    validation.enabledValidationFeatureCount = 1; validation.pEnabledValidationFeatures = &sync;
    VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO}; ii.pApplicationInfo = &app; ii.pNext = &validation;
    ii.enabledLayerCount = 1; ii.ppEnabledLayerNames = &layer; ii.enabledExtensionCount = 1; ii.ppEnabledExtensionNames = &debug_ext;
    VkInstance instance; check(vkCreateInstance(&ii, nullptr, &instance));
    auto create_debug = reinterpret_cast<PFN_vkCreateDebugUtilsMessengerEXT>(vkGetInstanceProcAddr(instance, "vkCreateDebugUtilsMessengerEXT"));
    auto destroy_debug = reinterpret_cast<PFN_vkDestroyDebugUtilsMessengerEXT>(vkGetInstanceProcAddr(instance, "vkDestroyDebugUtilsMessengerEXT"));
    VkDebugUtilsMessengerEXT messenger; check(create_debug(instance, &dbg, nullptr, &messenger));
    uint32_t n; check(vkEnumeratePhysicalDevices(instance, &n, nullptr)); assert(n);
    std::vector<VkPhysicalDevice> physicals(n); check(vkEnumeratePhysicalDevices(instance, &n, physicals.data())); auto pd = physicals[0];
    VkPhysicalDeviceProperties props; vkGetPhysicalDeviceProperties(pd, &props); std::printf("Vulkan 1.3: %s\n", props.deviceName);
    VkPhysicalDeviceRobustness2FeaturesEXT available{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT};
    VkPhysicalDeviceFeatures2 af{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2}; af.pNext = &available; vkGetPhysicalDeviceFeatures2(pd, &af); assert(available.nullDescriptor);
    vkGetPhysicalDeviceQueueFamilyProperties(pd, &n, nullptr); std::vector<VkQueueFamilyProperties> families(n); vkGetPhysicalDeviceQueueFamilyProperties(pd, &n, families.data());
    uint32_t family = 0; while (family < n && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++family; assert(family < n);
    float priority = 1; VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO}; qi.queueFamilyIndex = family; qi.queueCount = 1; qi.pQueuePriorities = &priority;
    VkPhysicalDeviceRobustness2FeaturesEXT enabled{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ROBUSTNESS_2_FEATURES_EXT}; enabled.nullDescriptor = VK_TRUE;
    const char *rob = VK_EXT_ROBUSTNESS_2_EXTENSION_NAME;
    VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO}; di.pNext = &enabled; di.queueCreateInfoCount = 1; di.pQueueCreateInfos = &qi;
    di.enabledExtensionCount = 1; di.ppEnabledExtensionNames = &rob; // robustBufferAccess and robustBufferAccess2 remain false
    VkDevice device; check(vkCreateDevice(pd, &di, nullptr, &device)); VkQueue queue; vkGetDeviceQueue(device, family, 0, &queue);
    constexpr size_t words = 4096; VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO}; bi.size = words * 4; bi.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    VkBuffer buffer; check(vkCreateBuffer(device, &bi, nullptr, &buffer)); VkMemoryRequirements req; vkGetBufferMemoryRequirements(device, buffer, &req);
    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp); uint32_t mt = 0;
    const auto wanted = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    while (mt < mp.memoryTypeCount && (!(req.memoryTypeBits & (1u << mt)) || (mp.memoryTypes[mt].propertyFlags & wanted) != wanted)) ++mt;
    assert(mt < mp.memoryTypeCount);
    VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; ai.allocationSize = req.size; ai.memoryTypeIndex = mt;
    VkDeviceMemory memory; check(vkAllocateMemory(device, &ai, nullptr, &memory)); check(vkBindBufferMemory(device, buffer, memory, 0));
    void *mapped; check(vkMapMemory(device, memory, 0, VK_WHOLE_SIZE, 0, &mapped));
    VkDescriptorSetLayoutBinding binding{0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
    VkDescriptorSetLayoutCreateInfo li{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO}; li.bindingCount = 1; li.pBindings = &binding;
    VkDescriptorSetLayout layout; check(vkCreateDescriptorSetLayout(device, &li, nullptr, &layout));
    VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT, 0, 4}; VkPipelineLayoutCreateInfo pli{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pli.setLayoutCount = 1; pli.pSetLayouts = &layout; pli.pushConstantRangeCount = 1; pli.pPushConstantRanges = &pc;
    VkPipelineLayout pl; check(vkCreatePipelineLayout(device, &pli, nullptr, &pl));
    VkDescriptorPoolSize size{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1}; VkDescriptorPoolCreateInfo dpi{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    dpi.maxSets = 1; dpi.poolSizeCount = 1; dpi.pPoolSizes = &size; VkDescriptorPool dp; check(vkCreateDescriptorPool(device, &dpi, nullptr, &dp));
    VkDescriptorSetAllocateInfo dsi{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO}; dsi.descriptorPool = dp; dsi.descriptorSetCount = 1; dsi.pSetLayouts = &layout;
    VkDescriptorSet set; check(vkAllocateDescriptorSets(device, &dsi, &set));
    VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; cpi.queueFamilyIndex = family; cpi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    VkCommandPool pool; check(vkCreateCommandPool(device, &cpi, nullptr, &pool));
    VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO}; ca.commandPool = pool; ca.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; ca.commandBufferCount = 1;
    VkCommandBuffer cb; check(vkAllocateCommandBuffers(device, &ca, &cb));
    unsigned runs = 0;
    for (unsigned bits : {8u, 16u}) for (bool sign : {false, true}) {
        std::string name = std::string(sign ? "s" : "u") + std::to_string(bits);
        std::ifstream file(std::string(argv[1]) + "/" + name + ".spv", std::ios::binary | std::ios::ate); assert(file);
        size_t bytes = static_cast<size_t>(file.tellg()); file.seekg(0); std::vector<uint32_t> code(bytes / 4); file.read(reinterpret_cast<char *>(code.data()), static_cast<std::streamsize>(bytes)); assert(file);
        VkShaderModuleCreateInfo smi{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO}; smi.codeSize = bytes; smi.pCode = code.data();
        VkShaderModule module; check(vkCreateShaderModule(device, &smi, nullptr, &module));
        VkComputePipelineCreateInfo pci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO}; pci.layout = pl;
        pci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO}; pci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT; pci.stage.module = module; pci.stage.pName = "main";
        VkPipeline pipeline; check(vkCreateComputePipelines(device, VK_NULL_HANDLE, 1, &pci, nullptr, &pipeline));
        for (VkDeviceSize offset : {VkDeviceSize(0), std::max<VkDeviceSize>(4, props.limits.minStorageBufferOffsetAlignment)})
        for (VkDeviceSize range : {1u, 2u, 3u, 4u, 5u, 255u, 256u, 257u, 511u, 512u, 2048u})
        for (uint32_t base : {0u, 2u, 0x80000000u, 0xffffffffu}) {
            std::memset(mapped, 0xa5, words * 4); std::array<uint32_t, words> expected; expected.fill(0xa5a5a5a5);
            const bool null = range == 2048 && base == 2; // include null descriptors without enabling robust access
            VkDescriptorBufferInfo info{null ? VK_NULL_HANDLE : buffer, null ? 0 : offset, null ? VK_WHOLE_SIZE : range};
            VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}; write.dstSet = set; write.dstBinding = 0; write.descriptorCount = 1; write.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER; write.pBufferInfo = &info;
            vkUpdateDescriptorSets(device, 1, &write, 0, nullptr);
            for (uint32_t lane = 0; lane < 256 && !null; ++lane) {
                const uint32_t per_word = 32 / bits, word = base + lane / per_word, field = lane % per_word;
                if (word >= range / 4) continue;
                const uint32_t mask = bits == 8 ? 255u : 65535u, value = (bits == 8 ? 0x80u : 0x8000u) + field;
                auto &out = expected[offset / 4 + word]; out = (out & ~(mask << (field * bits))) | (value << (field * bits));
            }
            check(vkResetCommandBuffer(cb, 0)); VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; check(vkBeginCommandBuffer(cb, &begin));
            vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline); vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &set, 0, nullptr);
            vkCmdPushConstants(cb, pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, 4, &base); vkCmdDispatch(cb, 1, 1, 1);
            VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; barrier.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT; barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
            vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &barrier, 0, nullptr, 0, nullptr); check(vkEndCommandBuffer(cb));
            VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO}; submit.commandBufferCount = 1; submit.pCommandBuffers = &cb;
            VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; VkFence fence; check(vkCreateFence(device, &fi, nullptr, &fence));
            check(vkQueueSubmit(queue, 1, &submit, fence)); check(vkWaitForFences(device, 1, &fence, VK_TRUE, 10000000000ull));
            auto *actual = static_cast<uint32_t *>(mapped);
            for (size_t i = 0; i < words; ++i) if (actual[i] != expected[i]) { std::fprintf(stderr, "%s offset=%llu range=%llu base=%x word=%zu: %08x != %08x\n", name.c_str(), static_cast<unsigned long long>(offset), static_cast<unsigned long long>(range), base, i, actual[i], expected[i]); return 1; }
            vkDestroyFence(device, fence, nullptr); ++runs;
        }
        vkDestroyPipeline(device, pipeline, nullptr); vkDestroyShaderModule(device, module, nullptr);
    }
    image_tests(pd, device, queue, cb, buffer, mapped);
    vkDestroyCommandPool(device, pool, nullptr); vkDestroyDescriptorPool(device, dp, nullptr); vkDestroyPipelineLayout(device, pl, nullptr); vkDestroyDescriptorSetLayout(device, layout, nullptr);
    vkUnmapMemory(device, memory); vkFreeMemory(device, memory, nullptr); vkDestroyBuffer(device, buffer, nullptr);
    vkDestroyDevice(device, nullptr); destroy_debug(instance, messenger, nullptr); vkDestroyInstance(instance, nullptr);
    std::printf("PASS: %u contended dispatches, all allocation sentinels checked, %u validation errors\n", runs, errors);
    return errors ? 1 : 0;
}
