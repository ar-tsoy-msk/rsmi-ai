import { CapacitorHttp, type HttpOptions } from "@capacitor/core"

/**
 * Configuration options for HTTP requests
 */
export interface HttpRequestOptions {
  url: string
  method?: "GET" | "POST" | "PUT" | "DELETE" | "PATCH"
  headers?: Record<string, string>
  data?: any
  params?: Record<string, string>
  timeout?: number
  connectTimeout?: number
  readTimeout?: number
}

/**
 * Response interface that matches both CapacitorHttp and fetch responses
 */
export interface HttpRequestResponse<T = any> {
  status: number
  statusText?: string
  data: T
  headers: Record<string, string>
  url: string
}

/**
 * HTTP error class for better error handling
 */
export class HttpError extends Error {
  public status: number
  public response?: any
  public originalError?: Error

  constructor(message: string, status: number, response?: any, originalError?: Error) {
    super(message)
    this.name = "HttpError"
    this.status = status
    this.response = response
    this.originalError = originalError
  }
}

/**
 * Robust HTTP client that uses CapacitorHttp with automatic fallback to fetch.
 * This handles certificate validation issues and provides a consistent API.
 */
export class HttpClient {
  /**
   * Make an HTTP request with automatic fallback
   */
  static async request<T = any>(options: HttpRequestOptions): Promise<HttpRequestResponse<T>> {
    const {
      url,
      method = "GET",
      headers = {},
      data,
      params,
      timeout = 30000,
      connectTimeout = 30000,
      readTimeout = 30000,
    } = options

    // Build URL with query parameters
    const finalUrl = params ? `${url}?${new URLSearchParams(params)}` : url

    // Prepare CapacitorHttp options
    const capacitorOptions: HttpOptions = {
      url: finalUrl,
      method,
      headers,
      data,
      connectTimeout,
      readTimeout,
    }

    try {
      // Try CapacitorHttp first
      console.debug("Attempting CapacitorHttp request to:", finalUrl)
      const response = await CapacitorHttp.request(capacitorOptions)

      if (response.status >= 400) {
        throw new HttpError(
          `HTTP ${response.status}: ${response.data || "Request failed"}`,
          response.status,
          response.data,
        )
      }

      return {
        status: response.status,
        statusText: `${response.status}`,
        data: response.data,
        headers: response.headers || {},
        url: response.url || finalUrl,
      }
    } catch (error) {
      console.warn("CapacitorHttp failed, attempting fallback fetch:", error)

      // Check if it's a certificate-related error
      const isCertError =
        error instanceof Error &&
        (error.message?.includes("CertPathValidatorException") ||
          error.message?.includes("SSLHandshakeException") ||
          error.message?.includes("Trust anchor"))

      if (isCertError) {
        console.info("Certificate error detected, using fetch fallback")
      }

      // Fallback to standard fetch
      try {
        const fetchOptions: RequestInit = {
          method,
          headers,
          signal: timeout ? AbortSignal.timeout(timeout) : undefined,
        }

        // Add body for non-GET requests
        if (method !== "GET" && data) {
          fetchOptions.body = typeof data === "string" ? data : JSON.stringify(data)
        }

        console.debug("Attempting fetch request to:", finalUrl)
        const response = await fetch(finalUrl, fetchOptions)

        let responseData: T
        const contentType = response.headers.get("content-type")

        if (contentType?.includes("application/json")) {
          responseData = await response.json()
        } else {
          responseData = (await response.text()) as T
        }

        if (!response.ok) {
          throw new HttpError(
            `HTTP ${response.status}: ${responseData || response.statusText}`,
            response.status,
            responseData,
          )
        }

        // Convert Headers to plain object
        const headersObj: Record<string, string> = {}
        response.headers.forEach((value, key) => {
          headersObj[key] = value
        })

        return {
          status: response.status,
          statusText: response.statusText,
          data: responseData,
          headers: headersObj,
          url: response.url,
        }
      } catch (fetchError) {
        console.error("Both CapacitorHttp and fetch failed:", fetchError)

        // Provide user-friendly error messages
        if (isCertError) {
          throw new HttpError(
            "Certificate validation failed. Please check your network connection and try again.",
            0,
            null,
            error instanceof Error ? error : new Error(String(error)),
          )
        }

        if (fetchError instanceof Error) {
          if (fetchError.name === "AbortError") {
            throw new HttpError("Request timeout", 0, null, fetchError)
          }
          if (fetchError.message?.includes("NetworkError") || fetchError.message?.includes("Failed to fetch")) {
            throw new HttpError("Network error. Please check your internet connection.", 0, null, fetchError)
          }
        }

        // Re-throw fetch error if it's an HttpError
        if (fetchError instanceof HttpError) {
          throw fetchError
        }

        // Wrap unknown errors
        throw new HttpError(
          `Request failed: ${fetchError instanceof Error ? fetchError.message : String(fetchError)}`,
          0,
          null,
          fetchError instanceof Error ? fetchError : new Error(String(fetchError)),
        )
      }
    }
  }

  /**
   * Convenience method for GET requests
   */
  static async get<T = any>(
    url: string,
    options?: Omit<HttpRequestOptions, "url" | "method">,
  ): Promise<HttpRequestResponse<T>> {
    return this.request<T>({ ...options, url, method: "GET" })
  }

  /**
   * Convenience method for POST requests
   */
  static async post<T = any>(
    url: string,
    data?: any,
    options?: Omit<HttpRequestOptions, "url" | "method" | "data">,
  ): Promise<HttpRequestResponse<T>> {
    return this.request<T>({ ...options, url, method: "POST", data })
  }

  /**
   * Convenience method for PUT requests
   */
  static async put<T = any>(
    url: string,
    data?: any,
    options?: Omit<HttpRequestOptions, "url" | "method" | "data">,
  ): Promise<HttpRequestResponse<T>> {
    return this.request<T>({ ...options, url, method: "PUT", data })
  }

  /**
   * Convenience method for DELETE requests
   */
  static async delete<T = any>(
    url: string,
    options?: Omit<HttpRequestOptions, "url" | "method">,
  ): Promise<HttpRequestResponse<T>> {
    return this.request<T>({ ...options, url, method: "DELETE" })
  }

  /**
   * Convenience method for PATCH requests
   */
  static async patch<T = any>(
    url: string,
    data?: any,
    options?: Omit<HttpRequestOptions, "url" | "method" | "data">,
  ): Promise<HttpRequestResponse<T>> {
    return this.request<T>({ ...options, url, method: "PATCH", data })
  }
}

/**
 * Default export for convenience
 */
export default HttpClient

/**
 * Legacy compatibility - matches CapacitorHttp.request interface
 */
export const request = HttpClient.request
