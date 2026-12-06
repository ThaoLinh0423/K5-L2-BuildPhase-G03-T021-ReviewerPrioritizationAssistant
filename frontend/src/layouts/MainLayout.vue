<template>
  <div class="app-shell">
    <aside class="sidebar"><div class="brand"><div class="brand-mark">R</div><div>Review<span>Lens</span><small>AI QUALITY WORKSPACE</small></div></div>
      <div class="nav-caption">WORKSPACE</div><nav><router-link to="/" exact-active-class="nav-active"><span>▦</span> Tổng quan</router-link><router-link to="/sessions" active-class="nav-active"><span>▤</span> Phiên kiểm duyệt</router-link></nav>
      <div class="sidebar-bottom"><div class="live-dot"></div><div><strong>BDD100K</strong><small>YOLO · LightGBM</small></div></div>
    </aside>
    <div class="app-content"><header class="header"><div><strong>Reviewer Prioritization Assistant</strong><small>Build Phase / G03 · T021</small></div><div class="header-chip">AI-assisted annotation QA</div></header><main><router-view :key="$route.path" /></main></div>
  </div>
</template>
