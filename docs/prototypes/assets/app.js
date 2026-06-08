/* 原型交互脚本 — 非生产代码 */
/** 逐页卡片：每页独立 预览/代码 Tab */
function initSlideTabs() {
  document.querySelectorAll('[data-slide-card]').forEach((card) => {
    const tabs = card.querySelectorAll('.slide-tab');
    const preview = card.querySelector('[data-slide-preview]');
    const code = card.querySelector('[data-slide-code]');
    tabs.forEach((tab) => {
      tab.addEventListener('click', () => {
        tabs.forEach((t) => t.classList.remove('active'));
        tab.classList.add('active');
        const isCode = tab.dataset.slideTab === 'code';
        if (preview) preview.classList.toggle('hidden', isCode);
        if (code) code.classList.toggle('visible', isCode);
      });
    });
    const copyBtn = card.querySelector('.btn-copy');
    if (copyBtn) {
      copyBtn.addEventListener('click', () => {
        const text = card.querySelector('pre')?.textContent || '';
        navigator.clipboard?.writeText(text).then(() => {
          copyBtn.textContent = '已复制';
          setTimeout(() => { copyBtn.textContent = '复制'; }, 1500);
        });
      });
    }
  });
}

function initDrawer() {
  const openers = document.querySelectorAll('[data-open-settings]');
  const overlay = document.getElementById('settings-overlay');
  const drawer = document.getElementById('settings-drawer');
  const closers = document.querySelectorAll('[data-close-settings]');
  if (!overlay || !drawer) return;
  const open = () => { overlay.classList.add('open'); drawer.classList.add('open'); };
  const close = () => { overlay.classList.remove('open'); drawer.classList.remove('open'); };
  openers.forEach((el) => el.addEventListener('click', open));
  closers.forEach((el) => el.addEventListener('click', close));
  overlay.addEventListener('click', close);
}

function initFlowDemo() {
  const next = document.getElementById('flow-next');
  if (!next) return;
  const pages = [
    'workspace-empty.html',
    'workspace-outlining.html',
    'workspace-generating.html',
    'workspace-completed.html',
  ];
  let i = 0;
  next.addEventListener('click', () => {
    i = (i + 1) % pages.length;
    window.location.href = pages[i];
  });
}

document.addEventListener('DOMContentLoaded', () => {
  initSlideTabs();
  initDrawer();
  initFlowDemo();
});
