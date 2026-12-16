import axios, { type AxiosResponse, type AxiosError } from 'axios'
import type { ApiEnvelope } from '@/types/api'

/**
 * 企业级 HTTP 客户端：
 * - baseURL 走 Vite 代理（/api/v1），生产可由 VITE_API_BASE 覆盖为直连地址；
 * - 约定：成功响应为业务 JSON（由各接口类型约束）；
 *   错误响应（4xx/5xx）为统一信封 {code,msg,data,detail?}，在拦截器中转成 ApiError；
 * - 网络/500 错误统一映射为可读中文消息。
 */
const BASE_URL = import.meta.env.VITE_API_BASE || '/api/v1'

export const http = axios.create({
  baseURL: BASE_URL,
  timeout: 180_000,
})

export class ApiError extends Error {
  code: number
  detail?: string
  constructor(code: number, message: string, detail?: string) {
    super(message)
    this.code = code
    this.detail = detail
  }
}

//正确返回：AxiosResponse对象，AxiosResponse.data=后端返回的实体类
//错误返回：Promise<reject>
http.interceptors.response.use(
  (res: AxiosResponse) => res,
  (err: AxiosError<ApiEnvelope>) => {
    //err.response:AxiosResponse
    const status = err.response?.status
    const data = err.response?.data  //JSONResponse.content(code,msg,detail)
    if (data && typeof data === 'object' && 'code' in data) {
      return Promise.reject(new ApiError(data.code, data.msg || '请求失败', data.detail ?? undefined))
    }
    if (status === 422) {
      return Promise.reject(new ApiError(422, '请求参数校验失败', err.message))
    }
    if (status === 503) {
      return Promise.reject(new ApiError(503, 'Agent 尚未就绪，请检查后端启动日志', err.message))
    }
    if (status === 502) {
      return Promise.reject(new ApiError(502, '后端服务不可用或 Agent 调用失败', err.message))
    }
    if (status === 500) {
      return Promise.reject(new ApiError(500, '服务器内部错误', err.message))
    }
    if (!err.response) {
      return Promise.reject(
        new ApiError(0, '网络连接失败，请确认后端已启动（127.0.0.1:8000）', err.message),
      )
    }
    return Promise.reject(new ApiError(status ?? 0, err.message))
  },
)
