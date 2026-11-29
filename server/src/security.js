// Hashing, tokens and text cleaning.
import { createHash, createHmac, randomBytes, timingSafeEqual } from 'node:crypto';

export const INSTALL_ID = /^[A-Za-z0-9_-]{22,64}$/;

export const randomToken = (bytes = 32) => randomBytes(bytes).toString('base64url');
export const randomId = (bytes = 12) => randomBytes(bytes).toString('hex');
export const sha256Hex = (text) => createHash('sha256').update(text).digest('hex');

/** What is stored in place of an installation id: a keyed hash that cannot be turned back into it. */
export function installHash(secret, installId) {
  return createHmac('sha256', secret).update(`install:${installId}`).digest('hex').slice(0, 40);
}

/**
 * What a rate-limit key holds in place of an address. The day is part of the input, so the same
 * address gives an unrelated value the next day, and the counters it is used in are deleted when
 * their window ends.
 */
export function addressHash(secret, address, now) {
  const day = new Date(now * 1000).toISOString().slice(0, 10);
  return createHmac('sha256', secret).update(`address:${day}:${address}`).digest('hex').slice(0, 32);
}

/** Compare a presented secret with stored SHA-256 digests in constant time. */
export function matchesAnyHash(presented, hashes) {
  const digest = createHash('sha256').update(presented).digest();
  let matched = false;
  for (const hash of hashes) {
    const stored = Buffer.from(hash, 'hex');
    if (stored.length === digest.length && timingSafeEqual(stored, digest)) matched = true;
  }
  return matched;
}

// Control characters, zero-width and direction-override characters: gone from every stored text.
// eslint-disable-next-line no-control-regex
const INVISIBLE = /[\u0000-\u0008\u000b-\u001f\u007f-\u009f​-‏‪-‮⁠-⁯﻿]/g;

/**
 * Text fit to store and show: normalised, no control or invisible characters, runs of space
 * folded, trimmed, cut to `limit` characters. With `lines`, single line breaks are kept.
 */
export function cleanText(value, limit, { lines = false } = {}) {
  if (typeof value !== 'string') return '';
  let text = value.normalize('NFC').replace(/\r\n?/g, '\n').replace(INVISIBLE, '');
  text = lines ? text.replace(/[^\S\n]+/g, ' ').replace(/ ?\n ?/g, '\n').replace(/\n{3,}/g, '\n\n')
    : text.replace(/\s+/g, ' ');
  return [...text.trim()].slice(0, limit).join('').trim();
}

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (found) => ESCAPES[found]);
