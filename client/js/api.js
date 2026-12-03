export class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function normalizeDetail(data) {
  if (!data) return "Ошибка запроса";
  if (typeof data === "string") return data;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail.map((item) => item.msg || String(item)).join(", ");
  }
  if (data.error) return String(data.error);
  return "Ошибка запроса";
}

export async function api(path, options = {}) {
  const { redirectOn401 = true, ...fetchOptions } = options;
  const headers = new Headers(fetchOptions.headers || {});
  if (
    fetchOptions.body &&
    !(fetchOptions.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }
  let response;
  try {
    response = await fetch(`/api${path}`, {
      credentials: "same-origin",
      ...fetchOptions,
      headers,
    });
  } catch (error) {
    throw new ApiError("Сервер недоступен. Проверьте подключение.", 0, null);
  }

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (response.status === 401 && redirectOn401) {
    window.location.hash = "#/login";
    window.location.reload();
    throw new ApiError("Требуется авторизация", 401, data);
  }

  if (!response.ok) {
    throw new ApiError(normalizeDetail(data), response.status, data);
  }
  return data;
}

export function post(path, body) {
  return api(path, { method: "POST", body: JSON.stringify(body) });
}

export function put(path, body) {
  return api(path, { method: "PUT", body: JSON.stringify(body) });
}

export function patch(path, body) {
  return api(path, { method: "PATCH", body: JSON.stringify(body) });
}

export function del(path) {
  return api(path, { method: "DELETE" });
}

export function upload(path, formData) {
  return api(path, { method: "POST", body: formData });
}

export async function download(path, fallbackName = "file") {
  let response;
  try {
    response = await fetch(`/api${path}`, { credentials: "same-origin" });
  } catch {
    throw new ApiError("Сервер недоступен", 0);
  }
  if (response.status === 401) {
    window.location.hash = "#/login";
    window.location.reload();
    throw new ApiError("Требуется авторизация", 401);
  }
  if (!response.ok) {
    let data = null;
    try {
      data = await response.json();
    } catch {
      /* ignore */
    }
    throw new ApiError(normalizeDetail(data), response.status, data);
  }
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match ? match[1] : fallbackName;
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
