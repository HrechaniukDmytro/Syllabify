import { invoke, isTauri } from '@tauri-apps/api/core'

let apiBaseUrl: Promise<string> | undefined

export async function apiUrl(path: string): Promise<string> {
  if (!isTauri()) {
    return path
  }

  apiBaseUrl ??= invoke<string>('api_base_url')
  return `${await apiBaseUrl}${path}`
}
