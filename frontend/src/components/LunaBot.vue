<script setup>
import { computed, useId } from 'vue';

const props = defineProps({
  mood: { type: String, default: 'idle', validator: (value) => ['idle', 'happy', 'thinking', 'sleep'].includes(value) },
  variant: { type: String, default: 'full', validator: (value) => ['full', 'head'].includes(value) },
  still: { type: Boolean, default: false },
  performing: { type: Boolean, default: false },
  greeting: { type: Boolean, default: false },
});
const id = `luna-${useId()}`;
const paint = (name) => `url(#${id}-${name})`;
const activePerformance = computed(() => props.performing && !props.still && props.mood !== 'sleep');
const activeGreeting = computed(() => props.greeting && props.mood === 'idle' && !props.still && !props.performing);
const dancing = computed(() => activePerformance.value && props.mood === 'idle');
const droplets = [
  { x: -90, y: -60, angle: -55, color: '#f3d86b' },
  { x: -47, y: -99, angle: -25, color: '#b5e76b' },
  { x: 8, y: -115, angle: 5, color: '#d7ace4' },
  { x: 65, y: -84, angle: 40, color: '#f6aaa6' },
  { x: 99, y: -35, angle: 75, color: '#71e5de' },
  { x: 83, y: 29, angle: 120, color: '#b6eda4' },
  { x: -76, y: 35, angle: -120, color: '#7be9df' },
  { x: -110, y: -8, angle: -80, color: '#83dce9' },
];
</script>

<template>
  <svg
    class="luna-bot"
    :class="[`mood-${mood}`, `variant-${variant}`, { performing: activePerformance, greeting: activeGreeting, still }]"
    :viewBox="variant === 'head' ? '775 170 475 500' : '740 120 510 910'"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
    focusable="false"
  >
    <defs>
      <linearGradient :id="`${id}-shell`" x1="0" y1="1" x2="1" y2="0">
        <stop offset="0" stop-color="#06c8ee" />
        <stop offset=".48" stop-color="#05deca" />
        <stop offset=".8" stop-color="#81e9a6" />
        <stop offset="1" stop-color="#c4f285" />
      </linearGradient>
      <linearGradient :id="`${id}-visor`" x1="0" y1="0" x2="0" y2="1">
        <stop stop-color="#02253a" />
        <stop offset="1" stop-color="#000914" />
      </linearGradient>
      <radialGradient :id="`${id}-shadow`">
        <stop stop-color="#b8dada" stop-opacity=".85" />
        <stop offset="1" stop-color="#b8dada" stop-opacity="0" />
      </radialGradient>
      <radialGradient :id="`${id}-eye-glow`">
        <stop stop-color="#469bd5" stop-opacity=".65" />
        <stop offset="1" stop-color="#469bd5" stop-opacity="0" />
      </radialGradient>
      <radialGradient :id="`${id}-warm-glow`">
        <stop stop-color="#ffe48a" stop-opacity=".9" />
        <stop offset="1" stop-color="#ffe48a" stop-opacity="0" />
      </radialGradient>
    </defs>
    <ellipse v-if="variant === 'full'" class="luna-shadow" cx="1015" cy="960" rx="130" ry="50" :fill="paint('shadow')" />
    <g class="luna-float">
      <g v-if="variant === 'full'" class="luna-left-arm-pose">
        <g class="luna-left-arm">
          <path d="M900 680 C858 665 805 641 775 654 C724 668 790 717 835 733 C860 743 887 745 905 731 Z" fill="#05bcd8" stroke="#08aebd" stroke-width="1.5" />
          <g class="luna-motion-arcs" fill="none" stroke="#169faa" stroke-width="3" stroke-linecap="round">
            <path d="M760 628 Q741 638 739 657" />
            <path d="M748 618 Q724 631 723 653" />
          </g>
        </g>
      </g>
      <g v-if="variant === 'full'" class="luna-body">
        <path d="M912 669 H1118 C1150 669 1168 693 1162 725 C1150 800 1125 893 1040 893 H1005 C925 893 900 800 877 730 C866 693 885 669 912 669 Z" :fill="paint('shell')" stroke="#0fc7c6" stroke-width="1.5" />
        <g class="luna-right-arm">
          <path d="M1145 686 C1106 688 1091 705 1096 745 L1100 806 C1102 834 1114 850 1135 850 C1154 840 1181 779 1179 735 C1178 706 1164 688 1145 686 Z" fill="#0dcbc4" />
          <path d="M1152 687 C1121 683 1105 705 1108 739 L1113 803 C1115 830 1126 848 1138 847 C1157 831 1180 773 1177 733 C1176 706 1166 691 1152 687 Z" :fill="paint('shell')" stroke="#10c2bd" stroke-width="1.5" />
          <path d="M1155 696 C1170 692 1179 725 1175 750 C1172 773 1164 766 1160 743 C1157 724 1148 704 1155 696 Z" fill="#ecfffb" />
          <circle cx="1169" cy="769" r="3.5" fill="#ecfffb" />
        </g>
      </g>
      <g class="luna-head-pose">
        <g class="luna-head">
          <circle v-if="mood === 'thinking' || dancing" class="luna-antenna-glow" cx="1011" cy="201" r="65" :fill="paint('warm-glow')" />
          <rect x="1004" y="212" width="14" height="82" rx="5" :fill="paint('shell')" />
          <circle cx="1011" cy="201" r="18" :fill="paint('shell')" stroke="#55dcb3" stroke-width="1.5" />
          <ellipse cx="1018" cy="195" rx="5" ry="6" fill="#f4fff1" />
          <rect x="949" y="291" width="124" height="40" rx="12" :fill="paint('shell')" stroke="#39d1ba" stroke-width="1.5" />
          <path d="M1035 294 H1057 Q1070 294 1070 309" fill="none" stroke="#f5ffe6" stroke-width="3" stroke-linecap="round" />
          <path d="M790 495 C790 390 865 320 970 320 H1055 C1160 320 1233 390 1233 495 V556 C1233 615 1190 657 1130 657 H893 C833 657 790 615 790 556 Z" :fill="paint('shell')" stroke="#22c9bf" stroke-width="1.5" />
          <circle cx="1100" cy="340" r="6.5" fill="#f8ffeb" />
          <path d="M1122 348 C1111 355 1126 379 1141 393 C1156 409 1171 378 1165 369 C1156 359 1134 346 1122 348 Z" fill="#f8ffeb" />
          <path d="M838 513 C845 455 885 417 950 417 H1075 C1135 417 1178 455 1184 513 C1186 535 1168 549 1146 549 H878 C854 549 836 535 838 513 Z" :fill="paint('visor')" stroke="#a5efdc" stroke-width="1.5" />
          <path d="M1089 426 C1126 434 1154 460 1167 493 C1150 475 1124 448 1089 430 Q1083 426 1089 426 Z" fill="#fff" />
          <g class="luna-mood-face">
            <g v-if="mood === 'idle' || mood === 'thinking'" class="luna-eyes-open luna-blink">
              <g v-for="cx in [940, 1076]" :key="cx" :class="{ 'luna-eye-right': cx === 1076 }">
                <circle :cx="cx" cy="488" r="51" :fill="paint('eye-glow')" />
                <circle :cx="cx" cy="488" r="35" fill="#011725" stroke="#fff" stroke-width="4" />
                <circle :cx="cx + 9" cy="481" r="12" fill="#f4ffff" />
                <circle :cx="cx - 4" cy="511" r="5" fill="#fff" />
                <circle :cx="cx - 18" cy="505" r="3" fill="#fff" />
              </g>
              <path v-if="activeGreeting" class="luna-wink" d="M1042 504 Q1076 466 1110 504" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" />
            </g>
            <g v-else-if="mood === 'happy'" class="luna-eyes-happy" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round">
              <path d="M906 504 Q940 466 974 504" />
              <path d="M1042 504 Q1076 466 1110 504" />
            </g>
            <g v-else class="luna-eyes-sleep" fill="none" stroke="#e1fcfb" stroke-width="6" stroke-linecap="round">
              <path d="M912 498 H968" />
              <path d="M1048 498 H1104" />
            </g>
            <g v-if="mood === 'idle' || mood === 'thinking'" class="luna-mouth-open">
              <path d="M976 573 L1066 564 C1067 623 996 628 976 573 Z" fill="#05a6a5" />
              <path d="M979 570 L1062 562 Q1067 561 1066 566 L1064 578 L984 588 Q978 582 976 575 Q975 571 979 570 Z" fill="#e1fcfb" stroke="#08bab6" stroke-width="1.5" />
            </g>
            <path v-else-if="mood === 'happy'" class="luna-mouth-happy" d="M978 577 Q1017 610 1056 577" fill="none" stroke="#e1fcfb" stroke-width="5" stroke-linecap="round" />
            <path v-else class="luna-mouth-sleep" d="M997 582 H1037" fill="none" stroke="#e1fcfb" stroke-width="5" stroke-linecap="round" />
          </g>
          <g v-if="dancing" class="luna-performance-face" fill="none" stroke="#e1fcfb" stroke-width="6" stroke-linecap="round">
            <path d="M906 504 Q940 466 974 504 M1042 504 Q1076 466 1110 504" />
            <path d="M978 577 Q1017 610 1056 577" stroke-width="5" />
          </g>
          <g v-if="dancing" class="luna-sparkles" fill="#fff">
            <g v-for="cx in [940, 1076]" :key="cx" :transform="`translate(${cx} 488)`">
              <path class="luna-sparkle" d="M0 -23 C3 -6 6 -3 23 0 C6 3 3 6 0 23 C-3 6 -6 3 -23 0 C-6 -3 -3 -6 0 -23 Z" />
            </g>
          </g>
          <g v-if="dancing" class="luna-burst">
            <g v-for="(drop, index) in droplets" :key="index" :style="{ '--dx': `${drop.x}px`, '--dy': `${drop.y}px` }" class="luna-droplet">
              <path :transform="`translate(1011 201) rotate(${drop.angle}) scale(2.2)`" d="M0 0 C-8 -9 -11 -20 -5 -24 C5 -29 9 -14 0 0 Z" :fill="drop.color" />
            </g>
          </g>
        </g>
      </g>
    </g>
  </svg>
</template>

<style scoped>
.luna-bot { display: block; overflow: visible; width: auto; height: 100%; }
.luna-float { animation: luna-float 4s ease-in-out infinite; }
.luna-shadow { transform-box: fill-box; transform-origin: center; animation: luna-shadow 4s ease-in-out infinite; }
.luna-head, .luna-head-pose { transform-box: fill-box; transform-origin: 50% 100%; }
.luna-left-arm, .luna-left-arm-pose { transform-box: fill-box; transform-origin: 92% 65%; }
.luna-left-arm-pose { transform: rotate(-68deg); }
.mood-idle .luna-left-arm-pose { transform: rotate(0); }
.luna-blink { transform-box: fill-box; transform-origin: center; animation: luna-blink 5s linear infinite; }
.luna-motion-arcs { opacity: 0; }
.greeting .luna-left-arm { animation: luna-greeting-wave 4s ease-in-out infinite; }
.greeting .luna-motion-arcs { animation: luna-greeting-arcs 4s ease-in-out infinite; }
.greeting .luna-blink { animation: luna-greeting-blink 4s linear infinite; }
.greeting .luna-eye-right { animation: luna-greeting-eye 4s linear infinite; }
.luna-wink { opacity: 0; animation: luna-greeting-wink 4s linear infinite; }
.mood-thinking .luna-head-pose { transform: rotate(-4deg); }
.mood-thinking .luna-antenna-glow { transform-box: fill-box; transform-origin: center; animation: luna-think 2.4s ease-in-out infinite; }
.mood-sleep { opacity: .7; filter: saturate(.4); }
.mood-sleep .luna-float, .mood-sleep .luna-shadow { animation: none; }
.performing .luna-float { animation: luna-active-float 3.2s ease-in-out infinite; }
.performing .luna-shadow { animation: luna-active-shadow 3.2s ease-in-out infinite; }
.performing.mood-idle .luna-float { animation: luna-performance-float 4s ease-in-out infinite; }
.performing.mood-idle .luna-shadow { animation: luna-performance-shadow 4s ease-in-out infinite; }
.performing.mood-idle .luna-head { animation: luna-performance-tilt 4s ease-in-out infinite; }
.performing.mood-idle .luna-left-arm-pose { animation: luna-performance-arm-pose 4s ease-in-out infinite; }
.performing.mood-idle .luna-left-arm { animation: luna-performance-wave 4s ease-in-out infinite; }
.performing.mood-idle .luna-motion-arcs { animation: luna-performance-arcs 4s ease-in-out infinite; }
.performing.mood-idle .luna-blink { animation: luna-performance-blink 4s linear infinite; }
.performing.mood-idle .luna-antenna-glow { animation: luna-performance-glow 4s ease-in-out infinite; }
.performing.mood-idle .luna-mood-face { animation: luna-performance-open 4s linear infinite; }
.luna-performance-face { opacity: 0; animation: luna-performance-happy 4s linear infinite; }
.luna-droplet { transform-box: fill-box; transform-origin: center; opacity: 0; animation: luna-droplet 4s ease-out infinite; }
.luna-sparkle { transform-box: fill-box; transform-origin: center; opacity: 0; animation: luna-sparkle 4s ease-in-out infinite; }
@keyframes luna-float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-14px); } }
@keyframes luna-shadow { 0%, 100% { transform: scale(1); opacity: .8; } 50% { transform: scale(.88); opacity: .6; } }
@keyframes luna-active-float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-45px); } }
@keyframes luna-active-shadow { 0%, 100% { transform: scale(1); opacity: .8; } 50% { transform: scale(.78); opacity: .5; } }
@keyframes luna-performance-float { 0%, 50%, 100% { transform: translateY(0); } 25%, 75% { transform: translateY(-45px); } }
@keyframes luna-performance-shadow { 0%, 50%, 100% { transform: scale(1); opacity: .8; } 25%, 75% { transform: scale(.78); opacity: .5; } }
@keyframes luna-blink { 0%, 43%, 47%, 100% { transform: scaleY(1); } 45% { transform: scaleY(.06); } }
@keyframes luna-greeting-wave { 0%, 15%, 30%, 45%, 100% { transform: rotate(0); } 7.5%, 22.5%, 37.5% { transform: rotate(30deg); } }
@keyframes luna-greeting-arcs { 0%, 45%, 100% { opacity: 0; } 4%, 41% { opacity: .8; } }
@keyframes luna-greeting-blink { 0%, 20%, 24%, 100% { transform: scaleY(1); } 22% { transform: scaleY(.06); } }
@keyframes luna-greeting-eye { 0%, 58%, 70%, 100% { opacity: 1; } 59.5%, 68.5% { opacity: 0; } }
@keyframes luna-greeting-wink { 0%, 58%, 70%, 100% { opacity: 0; } 59.5%, 68.5% { opacity: 1; } }
@keyframes luna-think { 0%, 100% { transform: scale(.8); opacity: .35; } 50% { transform: scale(1.15); opacity: .8; } }
@keyframes luna-performance-tilt { 0%, 72%, 94%, 100% { transform: rotate(0); } 18% { transform: rotate(7deg); } 25% { transform: rotate(4deg); } 34% { transform: rotate(-7deg); } 42% { transform: rotate(-4deg); } 54% { transform: rotate(3deg); } 60% { transform: rotate(9deg); } }
@keyframes luna-performance-arm-pose { 0%, 50%, 100% { transform: rotate(0); } 54%, 94% { transform: rotate(-68deg); } }
@keyframes luna-performance-wave { 0%, 25%, 42%, 100% { transform: rotate(0); } 12% { transform: rotate(14deg); } 28%, 34%, 40% { transform: rotate(30deg); } 31%, 37% { transform: rotate(-8deg); } }
@keyframes luna-performance-arcs { 0%, 100% { opacity: .35; } 8%, 25%, 42% { opacity: .8; } 46%, 94% { opacity: 0; } }
@keyframes luna-performance-blink { 0%, 26%, 30%, 100% { transform: scaleY(1); } 28% { transform: scaleY(.06); } }
@keyframes luna-performance-glow { 0%, 40%, 65%, 100% { opacity: 0; } 45%, 58% { opacity: .9; } }
@keyframes luna-performance-open { 0%, 52%, 100% { opacity: 1; } 54%, 94% { opacity: 0; } }
@keyframes luna-performance-happy { 0%, 52%, 100% { opacity: 0; } 54%, 94% { opacity: 1; } }
@keyframes luna-droplet { 0%, 40% { transform: translate(0, 0) scale(.6); opacity: 0; } 43%, 59% { opacity: .95; } 65%, 100% { transform: translate(var(--dx), var(--dy)); opacity: 0; } }
@keyframes luna-sparkle { 0%, 58%, 75%, 100% { transform: scale(.6); opacity: 0; } 62%, 69% { transform: scale(1); opacity: 1; } 65%, 72% { transform: scale(.8); opacity: .45; } }
.luna-bot.still * { animation: none !important; }
@media (prefers-reduced-motion: reduce) {
  .luna-bot * { animation: none !important; }
  .luna-burst, .luna-sparkles, .luna-performance-face, .luna-motion-arcs, .luna-wink { display: none; }
  .luna-eye-right { opacity: 1; }
  .luna-mood-face { opacity: 1; }
  .luna-antenna-glow { opacity: .5; }
}
</style>
