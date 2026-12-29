<template>
  <span :class="['platform-mark', 'platform-' + type]" aria-hidden="true">
    <svg v-if="type === 3" viewBox="0 0 32 32" fill="none" stroke-width="4.4">
      <path
        v-for="(color, i) in ['#24f0e0', '#fa325d', 'white']"
        :key="color"
        :stroke="color"
        :transform="`translate(${[-1.3, 1.2, 0][i]} ${[-1, 1.3, 0][i]})`"
        d="M14 15a5.7 5.7 0 1 0 4.4 5.6V4c0 4.8 3.5 8 8.2 8"
      />
    </svg>
    <svg
      v-else-if="type === 2"
      viewBox="0 0 32 32"
      fill="none"
      stroke="white"
      stroke-linecap="round"
      stroke-width="3.5"
    >
      <path d="M14 16c-1-3-3-5-6-5-4 0-6 4-4 8 2 5 9 5 13-2l3-5c3-5 9-3 9 2 0 4-3 7-7 7-2 0-3-1-4-2" />
    </svg>
    <svg v-else-if="type === 4" viewBox="0 0 32 32" fill="none" stroke="white" stroke-width="2.5">
      <circle cx="10" cy="8" r="4" />
      <circle cx="22" cy="7" r="5" />
      <rect x="4" y="14" width="24" height="14" rx="5" />
      <rect x="11" y="19" width="10" height="4" rx="2" fill="white" />
    </svg>
    <b v-else-if="type === 1">小红书</b><b v-else>—</b>
  </span>
</template>
<script setup>
defineProps({ type: Number })
</script>
<style scoped>
.platform-mark {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: inline-grid;
  place-items: center;
  color: white;
  background: #151719;
  flex-shrink: 0;
  container-type: inline-size;
}
.platform-mark svg {
  width: 78%;
  height: auto;
}
.platform-mark b {
  font-size: 28cqw;
  letter-spacing: -0.04em;
  white-space: nowrap;
  font-weight: 600;
}
.platform-2 {
  background: #ed8114;
}
.platform-1 {
  background: #f72845;
}
.platform-4 {
  background: #fa5722;
}
</style>
