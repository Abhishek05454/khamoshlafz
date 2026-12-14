export type ApiPage<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type Category = {
  id: number;
  name: string;
};

export type Tag = {
  id: number;
  name: string;
};

export type Shayari = {
  id: number;
  title: string;
  content: string;
  language: string;
  slug: string;
  status: "draft" | "published";
  published_at: string | null;
  author: number;
  category: number | null;
  tags: number[];
  featured_image: string | null;
  image_alt_text: string;
  created_at: string;
  updated_at: string;
};

export type ShayariFilters = {
  search?: string;
  category?: number | string;
  tags?: Array<number | string>;
  language?: string;
  ordering?: "newest" | "oldest";
  page?: number;
  page_size?: number;
};

type ApiErrorBody = {
  detail?: string;
  [field: string]: unknown;
};

export class ApiError extends Error {
  readonly status: number;
  readonly body: ApiErrorBody | null;

  constructor(status: number, message: string, body: ApiErrorBody | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

let csrfToken: string | null = null;

export function setCsrfToken(token: string | null) {
  csrfToken = token;
}

function errorMessage(body: ApiErrorBody | null, status: number) {
  if (body?.detail) return body.detail;
  if (body) {
    for (const value of Object.values(body)) {
      if (typeof value === "string") return value;
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
    }
  }
  if (status === 401 || status === 403) return "Your session may have expired. Please sign in again.";
  if (status === 400) return "One or more filters are invalid. Please check the values and try again.";
  return "The request could not be completed.";
}

async function readError(response: Response): Promise<ApiError> {
  let body: ApiErrorBody | null = null;
  try {
    body = (await response.json()) as ApiErrorBody;
  } catch {
    body = null;
  }
  return new ApiError(response.status, errorMessage(body, response.status), body);
}

async function loadCsrfToken(): Promise<string> {
  if (csrfToken) return csrfToken;
  const response = await fetch("/api/auth/csrf/", {
    method: "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw await readError(response);
  const body = (await response.json()) as { csrf_token?: string };
  if (!body.csrf_token) throw new ApiError(response.status, "The CSRF token was not returned.");
  csrfToken = body.csrf_token;
  return csrfToken;
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-CSRFToken", await loadCsrfToken());
  }

  const response = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
  });
  if (!response.ok) throw await readError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function queryString(filters: ShayariFilters = {}) {
  const query = new URLSearchParams();
  if (filters.search?.trim()) query.set("search", filters.search.trim());
  if (filters.category !== undefined && String(filters.category)) query.set("category", String(filters.category));
  filters.tags?.forEach((tag) => query.append("tag", String(tag)));
  if (filters.language?.trim()) query.set("language", filters.language.trim());
  if (filters.ordering) query.set("ordering", filters.ordering);
  if (filters.page) query.set("page", String(filters.page));
  if (filters.page_size) query.set("page_size", String(filters.page_size));
  return query.toString();
}

function listUrl(path: string, filters: ShayariFilters = {}) {
  const query = queryString(filters);
  return query ? `${path}?${query}` : path;
}

export const publicApi = {
  listShayari(filters: ShayariFilters = {}) {
    return requestJson<ApiPage<Shayari>>(listUrl("/api/shayari/", filters));
  },
  listFeaturedShayari(filters: ShayariFilters = {}) {
    return requestJson<ApiPage<Shayari>>(listUrl("/api/shayari/featured/", filters));
  },
  getShayari(id: number | string) {
    return requestJson<Shayari>(`/api/shayari/${encodeURIComponent(id)}/`);
  },
  listCategories(page = 1, pageSize?: number) {
    return requestJson<ApiPage<Category>>(listUrl("/api/categories/", { page, page_size: pageSize }));
  },
  getCategory(id: number | string) {
    return requestJson<Category>(`/api/categories/${encodeURIComponent(id)}/`);
  },
  listTags(page = 1, pageSize?: number) {
    return requestJson<ApiPage<Tag>>(listUrl("/api/tags/", { page, page_size: pageSize }));
  },
  getTag(id: number | string) {
    return requestJson<Tag>(`/api/tags/${encodeURIComponent(id)}/`);
  },
};

export function imageUrl(path: string | null) {
  if (!path) return null;
  if (/^https?:\/\//i.test(path)) return path;
  const configuredOrigin = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
  return new URL(path, configuredOrigin).toString();
}
