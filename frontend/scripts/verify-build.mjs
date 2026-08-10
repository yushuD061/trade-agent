import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const dist = resolve(process.cwd(), 'dist')
const entries = ['workspace.html', 'customer.html', 'marketing.html']
const failures = []

for (const entry of entries) {
  const entryPath = resolve(dist, entry)
  if (!existsSync(entryPath)) {
    failures.push(`${entry} is missing`)
    continue
  }
  const html = readFileSync(entryPath, 'utf8')
  const assets = [...html.matchAll(/(?:src|href)="(\/vue-static\/assets\/[^"]+)"/g)]
  if (assets.length === 0) {
    failures.push(`${entry} has no /vue-static/assets reference`)
  }
  for (const [, publicPath] of assets) {
    const assetPath = resolve(dist, publicPath.replace('/vue-static/', ''))
    if (!existsSync(assetPath)) {
      failures.push(`${entry} references missing ${publicPath}`)
    }
  }
}

if (failures.length > 0) {
  throw new Error(`Frontend build verification failed:\n${failures.join('\n')}`)
}

console.log(`Verified ${entries.length} frontend entries in ${dist}`)
