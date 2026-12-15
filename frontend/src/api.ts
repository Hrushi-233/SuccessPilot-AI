import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
export let token = "";
export function auth(value: string) {
  token = value;
}
export async function request(path: string, method = "GET", data?: unknown) {
  const form = data instanceof FormData;
  const response = await fetch("/api/" + path, {
    method,
    headers: {
      "X-Workspace": "1",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(!form && data ? { "Content-Type": "application/json" } : {}),
    },
    body: form ? data : data ? JSON.stringify(data) : undefined,
  });
  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: "Service unavailable" }));
    if (response.status === 401 && token) {
      auth("");
      window.dispatchEvent(new Event("signed-out"));
    }
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : "Check the required fields and try again.",
    );
  }
  return response.json();
}
export function useData(path: string, enabled = true) {
  return useQuery({
    queryKey: [path],
    queryFn: () => request(path),
    enabled,
    refetchInterval: 30000,
    retry: false,
  });
}
export function useAction() {
  const cache = useQueryClient();
  const [notice, setNotice] = useState("");
  const mutation = useMutation({
    mutationFn: ({
      path,
      method,
      data,
    }: {
      path: string;
      method: string;
      data?: unknown;
    }) => request(path, method, data),
    onSuccess: () => cache.invalidateQueries(),
    onError: (e) => setNotice(e.message),
  });
  async function act(
    path: string,
    data?: unknown,
    method = "POST",
    message = "",
  ) {
    setNotice("");
    try {
      const r = await mutation.mutateAsync({ path, method, data });
      setNotice(message);
      return r;
    } catch {
      return undefined;
    }
  }
  return { act, notice, busy: mutation.isPending };
}
export const money = (n: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(n);
export function fileData(file: File) {
  const f = new FormData();
  f.append("file", file);
  return f;
}
