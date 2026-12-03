export const state = {
  user: null,
  meta: null,
  publicInfo: null,
};

export function setUser(user) {
  state.user = user;
}

export function setMeta(meta) {
  state.meta = meta;
}

export function setPublicInfo(info) {
  state.publicInfo = info;
}
