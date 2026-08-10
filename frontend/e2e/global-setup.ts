import type { FullConfig } from '@playwright/test'
import { spawn } from 'node:child_process'
import { resolve } from 'node:path'

const healthUrl = 'http://127.0.0.1:8877/workspace'

async function waitForServer(child: ReturnType<typeof spawn>) {
  const deadline = Date.now() + 30_000
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error(`Playwright fixture exited with code ${child.exitCode}`)
    try {
      const response = await fetch(healthUrl)
      if (response.ok) return
    } catch {
      // The fixture is still starting.
    }
    await new Promise((resolveWait) => setTimeout(resolveWait, 100))
  }
  throw new Error(`Playwright fixture did not become ready at ${healthUrl}`)
}

export default async function globalSetup(_config: FullConfig) {
  const python = process.env.NANOCLAW_PYTHON ?? resolve(
    '..',
    '.venv',
    process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python',
  )
  const child = spawn(python, [
    resolve('e2e/workspace_server.py'),
    '--dist', resolve('dist'),
    '--port', '8877',
  ], { stdio: 'ignore' })

  try {
    await waitForServer(child)
  } catch (error) {
    child.kill()
    throw error
  }

  return async () => {
    if (child.exitCode !== null) return
    await new Promise<void>((resolveExit) => {
      const timeout = setTimeout(resolveExit, 5_000)
      child.once('exit', () => {
        clearTimeout(timeout)
        resolveExit()
      })
      child.kill()
    })
  }
}
