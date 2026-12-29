import { createRouter, createWebHashHistory } from 'vue-router'

export const pages = [
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('../views/Dashboard.vue'),
    meta: { label: '工作台', icon: 'Grid' }
  },
  {
    path: '/account-management',
    name: 'AccountManagement',
    component: () => import('../views/AccountManagement.vue'),
    meta: { label: '账号管理', icon: 'User' }
  },
  {
    path: '/material-management',
    name: 'MaterialManagement',
    component: () => import('../views/MaterialManagement.vue'),
    meta: { label: '素材库', icon: 'FolderOpened' }
  },
  {
    path: '/publish-center',
    name: 'PublishCenter',
    component: () => import('../views/PublishCenter.vue'),
    meta: { label: '发布中心', icon: 'Promotion' }
  },
  {
    path: '/api-docs',
    name: 'ApiDocs',
    component: () => import('../views/ApiDocs.vue'),
    meta: { label: 'API 文档', icon: 'Reading' }
  },
  {
    path: '/about',
    name: 'About',
    component: () => import('../views/About.vue'),
    meta: { label: '关于 SAU', icon: 'InfoFilled' }
  }
]
const router = createRouter({
  history: createWebHashHistory(),
  routes: [...pages, { path: '/:pathMatch(.*)*', redirect: '/' }],
  scrollBehavior(to, from) {
    if (to.path !== from.path) return { top: 0 }
  }
})
router.afterEach((to) => {
  document.title = `${to.meta.label} · SAU 自媒体运营`
})
export default router
