#!/usr/bin/env bash
# Ambil repository upstream pada commit yang dipakai saat serah terima.
set -euo pipefail
dir="${1:-upstream}"
mkdir -p "$dir"
ambil() {
  local repo="$1" commit="$2" path="$dir/${1##*/}"
  [ -d "$path/.git" ] || git clone --filter=blob:none "https://github.com/$repo.git" "$path"
  git -C "$path" checkout --quiet "$commit"
  echo "$repo $(git -C "$path" rev-parse HEAD)"
}
ambil ultralytics/ultralytics e6a6c82e20061115c8ca47414399c8b806c448ce
# Repository ini tidak punya file LICENSE. Boleh dibaca sebagai referensi, jangan disalin ke kode PBMM.
ambil snehilsanyal/Construction-Site-Safety-PPE-Detection 19b73225e5c9b653d4101d4723e591f3e6cae615
