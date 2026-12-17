/** Convert only the assets embedded by the portable build to document-local
 * object URLs. Web deployments keep the original URLs and normal HTTP caching. */
declare global {
  interface Window {
    z50iiOffline?: (url: string) => string;
  }
}

export function assetUrl(url: string): string {
  return typeof window !== 'undefined' && window.z50iiOffline ? window.z50iiOffline(url) : url;
}
