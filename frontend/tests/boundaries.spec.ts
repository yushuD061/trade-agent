import { readFileSync, readdirSync, statSync } from 'node:fs'
import { dirname, extname, resolve, sep } from 'node:path'
import { describe, expect, it } from 'vitest'

const appsRoot = resolve(process.cwd(), 'src/apps')
const appNames = ['workspace', 'customer', 'marketing'] as const
const sourceExtensions = new Set(['.ts', '.vue'])
const importPattern = /(?:from\s+|import\s*\()\s*['"]([^'"]+)['"]/g

function sourceFiles(root: string): string[] {
  return readdirSync(root).flatMap((entry) => {
    const path = resolve(root, entry)
    return statSync(path).isDirectory()
      ? sourceFiles(path)
      : sourceExtensions.has(extname(path))
        ? [path]
        : []
  })
}

function normalize(path: string) {
  return path.toLowerCase()
}

function isWithin(path: string, root: string) {
  const prefix = normalize(root.endsWith(sep) ? root : `${root}${sep}`)
  return normalize(path).startsWith(prefix)
}

describe('application boundaries', () => {
  it.each(appNames)('%s does not import another application', (appName) => {
    const appRoot = resolve(appsRoot, appName)
    const forbiddenRoots = appNames
      .filter((candidate) => candidate !== appName)
      .map((candidate) => resolve(appsRoot, candidate))
    const violations: string[] = []

    for (const file of sourceFiles(appRoot)) {
      const source = readFileSync(file, 'utf8')
      for (const match of source.matchAll(importPattern)) {
        const specifier = match[1]
        let target: string | null = null
        if (specifier.startsWith('@/apps/')) {
          target = resolve(process.cwd(), 'src', specifier.slice(2))
        } else if (specifier.startsWith('.')) {
          target = resolve(dirname(file), specifier)
        }
        if (target && forbiddenRoots.some((root) => isWithin(target, root))) {
          violations.push(`${file}: ${specifier}`)
        }
      }
    }

    expect(violations).toEqual([])
  })

  it('shared infrastructure does not import application code', () => {
    const sharedRoot = resolve(process.cwd(), 'src/shared')
    const violations: string[] = []

    for (const file of sourceFiles(sharedRoot)) {
      const source = readFileSync(file, 'utf8')
      for (const match of source.matchAll(importPattern)) {
        const specifier = match[1]
        if (specifier.startsWith('@/apps/') || specifier.includes('/apps/')) {
          violations.push(`${file}: ${specifier}`)
        }
      }
    }

    expect(violations).toEqual([])
  })

  it('workspace does not use NanoClaw window globals', () => {
    const workspaceRoot = resolve(appsRoot, 'workspace')
    const violations = sourceFiles(workspaceRoot).filter((file) => (
      readFileSync(file, 'utf8').includes('window.NanoClaw')
    ))
    expect(violations).toEqual([])
  })
})
