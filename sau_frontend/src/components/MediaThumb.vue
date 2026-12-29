<template>
  <span class="thumb">
    <img
      v-if="file.kind === 'image' && !failed"
      loading="lazy"
      :src="mediaURL(file.file_path)"
      alt=""
      @error="failed = true"
    />
    <video
      v-else-if="file.kind === 'video' && !failed"
      :src="mediaURL(file.file_path) + '#t=0.1'"
      muted
      playsinline
      preload="metadata"
      @error="failed = true"
    />
    <el-icon v-else><Document /></el-icon>
    <el-icon v-if="file.kind === 'video'" class="play"><VideoPlay /></el-icon>
  </span>
</template>
<script setup>
import { ref } from 'vue'
import { mediaURL } from '@/stores/studio'
defineProps({ file: { type: Object, required: true } })
const failed = ref(false)
</script>
<style scoped>
.thumb {
  position: relative;
  display: grid;
  place-items: center;
  overflow: hidden;
  width: 64px;
  aspect-ratio: 16 / 10;
  border-radius: 7px;
  background: #e8eeeb;
  color: var(--muted);
  font-size: 20px;
  flex-shrink: 0;
}
.thumb img,
.thumb video {
  width: 100%;
  height: 100%;
  object-fit: cover;
  position: absolute;
  inset: 0;
}
.play {
  color: white;
  background: #132a2688;
  border-radius: 50%;
  position: absolute;
}
</style>
