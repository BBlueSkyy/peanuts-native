"""PEANUTS: execute dispatch checks recovered from PR #1, commit 4907fe31.

Use actual Vulkan headers and the production initialization/dispatch blocks with
controlled loader/device functions; no GPU or Android SDK is required.
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
VK = REPO / 'dm/gfx/vk_android'
PRELUDE = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
typedef struct VkAndroidSurfaceCreateInfoKHR VkAndroidSurfaceCreateInfoKHR;
typedef VkResult (VKAPI_PTR *PFN_vkCreateAndroidSurfaceKHR)(VkInstance, const VkAndroidSurfaceCreateInfoKHR *, const VkAllocationCallbacks *, VkSurfaceKHR *);
#define VK_KHR_ANDROID_SURFACE_EXTENSION_NAME "VK_KHR_android_surface"
#define VLOG(...) snprintf(note, sizeof note, __VA_ARGS__)
static char note[512];
#define VRED(...) snprintf(error, sizeof error, __VA_ARGS__)
static char error[512];
static uint32_t loader_version, device_version, requested;
static const char *missing;
static struct { VkInstance inst; VkPhysicalDevice pd; VkPhysicalDeviceProperties props;
    VkPhysicalDeviceMemoryProperties memp; int has_android_surface, bda, draw_count; } V;
static void noop(void) {}
static VkResult enumerate_version(uint32_t *v) { *v=loader_version; return VK_SUCCESS; }
static VkResult enumerate_extensions(const char *layer, uint32_t *n, VkExtensionProperties *p) { (void)layer; (void)p; *n=0; return VK_SUCCESS; }
static VkResult create_instance(const VkInstanceCreateInfo *ci, const VkAllocationCallbacks *a, VkInstance *i) {
    (void)a; requested=ci->pApplicationInfo->apiVersion; *i=(VkInstance)(uintptr_t)1; return VK_SUCCESS;
}
static VkResult enumerate_devices(VkInstance i, uint32_t *n, VkPhysicalDevice *p) { (void)i; *n=1; p[0]=(VkPhysicalDevice)(uintptr_t)2; return VK_SUCCESS; }
static void properties(VkPhysicalDevice pd, VkPhysicalDeviceProperties *p) { (void)pd; memset(p,0,sizeof *p); p->apiVersion=device_version; }
static void memory_properties(VkPhysicalDevice pd, VkPhysicalDeviceMemoryProperties *p) { (void)pd; memset(p,0,sizeof *p); }
static PFN_vkVoidFunction device_proc(VkDevice d, const char *name) { (void)d; return missing && !strcmp(name, missing) ? NULL : noop; }
static PFN_vkVoidFunction instance_proc(VkInstance i, const char *name) {
    (void)i; if (missing && !strcmp(name, missing)) return NULL;
#define FN(name_, fn) if (!strcmp(name, #name_)) return (PFN_vkVoidFunction)fn;
    FN(vkEnumerateInstanceVersion, enumerate_version) FN(vkEnumerateInstanceExtensionProperties, enumerate_extensions)
    FN(vkCreateInstance, create_instance) FN(vkEnumeratePhysicalDevices, enumerate_devices)
    FN(vkGetPhysicalDeviceProperties, properties) FN(vkGetPhysicalDeviceMemoryProperties, memory_properties)
    FN(vkGetDeviceProcAddr, device_proc)
#undef FN
    return noop;
}
static void *vka_driver_open(void) { return (void *)(uintptr_t)3; }
static __attribute__((unused)) const char *vka_driver_tag(void) { return "fixture"; }
static __attribute__((unused)) const char *vka_driver_load_status(void) { return "custom-library-mapped"; }
#define dlopen(...) ((void *)(uintptr_t)3)
#define dlsym(...) ((void *)instance_proc)
#define dlerror() "test loader"
static int has_ext(const VkExtensionProperties *p, uint32_t n, const char *name) {
    for (uint32_t i=0;i<n;i++) if (!strcmp(p[i].extensionName,name)) return 1; return 0;
}
'''
MAIN = r'''
int main(void) {
    const uint32_t versions[] = {VK_API_VERSION_1_1, VK_API_VERSION_1_2, VK_API_VERSION_1_3, VK_API_VERSION_1_4};
    for (unsigned i=0;i<4;i++) {
        loader_version=versions[i]; device_version=VK_API_VERSION_1_3;
        assert(initialize()); assert(requested==(i==3?VK_API_VERSION_1_4:VK_API_VERSION_1_3));
        assert(probe_target(loader_version)==requested);
        assert(dispatch(i<2));
    }
    loader_version=VK_API_VERSION_1_0; assert(!initialize());
    loader_version=VK_API_VERSION_1_1; device_version=VK_API_VERSION_1_2; assert(!initialize());
    device_version=VK_API_VERSION_1_3;
    const char *instance_missing[] = {"vkGetPhysicalDeviceFeatures2", "vkGetPhysicalDeviceProperties2", "vkGetDeviceProcAddr", "vkCreateDevice"};
    for (unsigned i=0;i<sizeof instance_missing/sizeof *instance_missing;i++) { missing=instance_missing[i]; assert(!initialize()); }
    missing=NULL; assert(initialize());
    const char *required[] = {REQUIRED_NAMES};
    V.bda=V.draw_count=1;
    for (unsigned i=0;i<sizeof required/sizeof *required;i++) { missing=required[i]; assert(!dispatch(1)); assert(strstr(error,missing)); }
    missing=NULL; assert(dispatch(1));
    V.bda=0; missing="vkGetBufferDeviceAddress"; assert(dispatch(1));
    V.draw_count=0; missing="vkCmdDrawIndirectCount"; assert(dispatch(1));
    puts("Vulkan loader 1.1/1.2 + device 1.3, dispatch failures, modern loaders and readiness target passed"); return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class LoaderCompatibility(unittest.TestCase):
    def test_recovered_initialization_and_dispatch(self):
        source = (VK / 'vka_dev.c').read_text()
        macros = (VK / 'vka.h').read_text().split('#define VKA_GLOBAL_FNS', 1)[1].split('extern vka_fns vk;', 1)[0]
        init = source.split('static int init_once(void) {', 1)[1].split('    uint32_t nq =', 1)[0]
        dispatch = source.split('    VKA_DEVICE_FNS(D)\n#undef D', 1)[1].split('    if (!fm5.maintenance5)', 1)[0]
        required = sorted(set(re.findall(r'NEED\((vk\w+)\)', dispatch)))
        self.assertGreater(len(required), 20)
        probe = (VK / 'vka_readiness.c').read_text()
        target = probe.split('    VkApplicationInfo ai =', 1)[1].split(';', 1)[0]
        program = PRELUDE + '\n#define VKA_GLOBAL_FNS' + macros + '\nstatic vka_fns vk;\n'
        program += 'static int initialize(void) {\n' + init + '\nreturn 1;\n}\n'
        program += 'static int dispatch(int legacy_loader) {\n#define D(f) vk.f = (PFN_##f)device_proc((VkDevice)0, #f);\nVKA_DEVICE_FNS(D)\n#undef D\n' + dispatch + '\nreturn 1;\n}\n'
        program += 'static uint32_t probe_target(uint32_t api) { VkApplicationInfo ai =' + target + '; return ai.apiVersion; }\n'
        program += MAIN.replace('REQUIRED_NAMES', ','.join('"' + n + '"' for n in required))
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'loader.c'; c.write_text(program); binary = Path(tmp) / 'loader'
            result = subprocess.run(['cc', '-O1', '-g', '-fsanitize=undefined', '-Wall', '-Werror', '-Wno-missing-field-initializers', '-Wno-misleading-indentation',
                                     '-I' + str(REPO / 'dm/third_party/vulkan-headers/include'), str(c), '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())


if __name__ == '__main__':
    unittest.main()
