import { safeWorkspaceNext } from './safeWorkspaceNext.js'

export function readAuthCallback(search) {
  const params = new URLSearchParams(search)
  const code = params.get('code')
  const tokenHash = params.get('token_hash')
  const nextValue = params.get('next')
  const callback = {
    code,
    flowId: params.get('sb_flow_id'),
    tokenHash,
    tokenType: tokenHash ? params.get('type') : null,
    next: nextValue === '/reset-password' ? '/reset-password' : safeWorkspaceNext(nextValue),
    providerError: params.get('error_description') || params.get('error'),
  }
  callback.safeSearch = callback.next === '/dashboard'
    ? ''
    : new URLSearchParams({ next: callback.next }).toString()
  return callback
}

export async function finishAuthCallback(callback, { exchangeAuthCode, verifyEmailTokenHash, refreshUser }) {
  let data
  if (callback.tokenHash) {
    if (callback.tokenType !== 'recovery') {
      throw new Error('This email link is invalid or unsupported. Request a new password reset link.')
    }
    data = await verifyEmailTokenHash(callback.tokenHash, callback.tokenType)
  } else if (callback.code) {
    data = await exchangeAuthCode(callback.code, callback.flowId)
  } else {
    throw new Error('No authentication code was returned. Please start sign-in again.')
  }

  if (!data?.session || !await refreshUser()) {
    throw new Error('Your session could not be verified.')
  }
  return callback.next
}
