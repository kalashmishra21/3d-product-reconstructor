import assert from 'node:assert/strict'
import test from 'node:test'
import { finishAuthCallback, readAuthCallback } from '../src/auth/authCallbackFlow.js'

test('recovery callback extracts and removes its one-time token from the address', () => {
  const callback = readAuthCallback('?token_hash=one-time-secret&type=recovery&next=%2Freset-password')
  assert.equal(callback.tokenHash, 'one-time-secret')
  assert.equal(callback.tokenType, 'recovery')
  assert.equal(callback.next, '/reset-password')
  assert.equal(callback.safeSearch, 'next=%2Freset-password')
})

test('PKCE callback retains its flow id and only allows internal workspace redirects', () => {
  const callback = readAuthCallback('?code=single-use-code&sb_flow_id=flow-123&next=https%3A%2F%2Fevil.example')
  assert.equal(callback.code, 'single-use-code')
  assert.equal(callback.flowId, 'flow-123')
  assert.equal(callback.next, '/dashboard')
  assert.equal(callback.safeSearch, '')
})

test('token-hash recovery verifies email in any browser and then verifies the session', async () => {
  const callback = readAuthCallback('?token_hash=one-time-secret&type=recovery&next=%2Freset-password')
  const calls = []
  const next = await finishAuthCallback(callback, {
    async verifyEmailTokenHash(tokenHash, type) { calls.push(['verifyOtp', tokenHash, type]); return { session: {} } },
    async exchangeAuthCode() { throw new Error('PKCE must not be used for a token-hash link') },
    async refreshUser() { calls.push(['refreshUser']); return { id: 'verified-user' } },
  })
  assert.deepEqual(calls, [['verifyOtp', 'one-time-secret', 'recovery'], ['refreshUser']])
  assert.equal(next, '/reset-password')
})

test('existing PKCE callback exchanges its code with the selected flow id', async () => {
  const callback = readAuthCallback('?code=single-use-code&sb_flow_id=flow-123&next=%2Fhistory')
  const calls = []
  const next = await finishAuthCallback(callback, {
    async exchangeAuthCode(code, flowId) { calls.push(['exchange', code, flowId]); return { session: {} } },
    async verifyEmailTokenHash() { throw new Error('PKCE flow must not verify an email token hash') },
    async refreshUser() { calls.push(['refreshUser']); return { id: 'verified-user' } },
  })
  assert.deepEqual(calls, [['exchange', 'single-use-code', 'flow-123'], ['refreshUser']])
  assert.equal(next, '/history')
})

test('callback rejects unsupported link types and unverified sessions', async () => {
  const unsupported = readAuthCallback('?token_hash=one-time-secret&type=signup')
  await assert.rejects(finishAuthCallback(unsupported, { verifyEmailTokenHash: async () => ({ session: {} }) }), /invalid or unsupported/)

  const recovery = readAuthCallback('?token_hash=one-time-secret&type=recovery')
  await assert.rejects(finishAuthCallback(recovery, {
    verifyEmailTokenHash: async () => ({ session: {} }),
    refreshUser: async () => null,
  }), /session could not be verified/)
})
