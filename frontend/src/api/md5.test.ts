import { describe, expect, it } from 'vitest'

import { md5 } from './md5'

describe('md5', () => {
  // Offizielle Prüfwerte aus RFC 1321, dem Dokument, das MD5 beschreibt
  it.each([
    ['', 'd41d8cd98f00b204e9800998ecf8427e'],
    ['a', '0cc175b9c0f1b6a831c399e269772661'],
    ['abc', '900150983cd24fb0d6963f7d28e17f72'],
    ['message digest', 'f96b697d7cb7938d525a2f31aaf161d0'],
    ['abcdefghijklmnopqrstuvwxyz', 'c3fcd3d76192e4007dfb496cca67e13b'],
    [
      '12345678901234567890123456789012345678901234567890123456789012345678901234567890',
      '57edf4a22be3c955ac49da2e2107b67a',
    ],
  ])('md5(%j) = %s', (text, expected) => {
    expect(md5(text)).toBe(expected)
  })

  // Die folgenden Prüfwerte stammen aus Pythons hashlib
  it('rechnet Umlaute als UTF-8, wie Navidrome', () => {
    expect(md5('Grüße')).toBe('49c5f675b49037b6044b803ac9d1a6d7')
  })

  it('stimmt an der Blockgrenze (55, 56 und 64 Zeichen)', () => {
    expect(md5('x'.repeat(55))).toBe('04364420e25c512fd958a70738aa8f72')
    expect(md5('x'.repeat(56))).toBe('668a72d5ba17f08e62dabcafad6db14b')
    expect(md5('x'.repeat(64))).toBe('c1bb4f81d892b2d57947682aeb252456')
  })
})
