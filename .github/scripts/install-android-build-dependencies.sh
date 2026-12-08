#!/usr/bin/env bash
# GitHub-hosted Ubuntu runners can stall on the Azure Ubuntu mirror.
set -euo pipefail

# Keep the distribution suites, components and signing keys intact.
# Replace the runner's mirror-list indirection and Azure HTTP/HTTPS mirror.
sources=()
if [[ -f /etc/apt/sources.list ]]; then
  sources+=(/etc/apt/sources.list)
fi
while IFS= read -r -d '' source; do
  sources+=("$source")
done < <(find /etc/apt/sources.list.d -maxdepth 1 -type f \( -name '*.list' -o -name '*.sources' \) -print0)
if (( ${#sources[@]} == 0 )); then
  echo "::error::No APT sources found"
  exit 1
fi
sudo sed -i -E \
  -e 's|mirror\+file:/etc/apt/apt-mirrors\.txt|https://archive.ubuntu.com/ubuntu|g' \
  -e 's|https?://azure\.archive\.ubuntu\.com/ubuntu|https://archive.ubuntu.com/ubuntu|g' \
  -e 's|http://archive\.ubuntu\.com/ubuntu|https://archive.ubuntu.com/ubuntu|g' \
  -e 's|http://security\.ubuntu\.com/ubuntu|https://security.ubuntu.com/ubuntu|g' \
  "${sources[@]}"

apt_options=(-o Acquire::Retries=2 -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20)
# Do not proceed with stale indexes after a failed refresh, or retry for the
# duration of the entire job. The outer deadlines also bound slow transfers.
sudo timeout --kill-after=15s 240s apt-get "${apt_options[@]}" -o APT::Update::Error-Mode=any update
sudo timeout --kill-after=15s 600s apt-get "${apt_options[@]}" -o DPkg::Lock::Timeout=60 install -y \
  zsh ninja-build cmake clang lld libz-dev libvpx-dev spirv-tools libvulkan1 libvulkan-dev mesa-vulkan-drivers vulkan-validationlayers
