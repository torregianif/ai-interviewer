import Axios, { AxiosHeaders, type AxiosError, type AxiosRequestConfig } from "axios";

export const AXIOS_INSTANCE = Axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? "http://localhost:8000",
});

export function withoutMultipartContentType(config: AxiosRequestConfig): AxiosRequestConfig {
  if (typeof FormData === "undefined" || !(config.data instanceof FormData) || !config.headers) {
    return config;
  }
  const headers = AxiosHeaders.from(config.headers as Parameters<typeof AxiosHeaders.from>[0]);
  headers.delete("Content-Type");
  return { ...config, headers };
}

export const customInstance = <T>(
  config: AxiosRequestConfig,
  options?: AxiosRequestConfig,
): Promise<T> => {
  return AXIOS_INSTANCE(withoutMultipartContentType({ ...config, ...options })).then(({ data }) => data);
};

export type ErrorType<TError> = AxiosError<TError>;
