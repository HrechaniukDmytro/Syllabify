import { spawnSync } from 'node:child_process'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const frontendDirectory = resolve(fileURLToPath(new URL('..', import.meta.url)))
const repositoryRoot = resolve(frontendDirectory, '..')
const pythonExecutable =
  process.platform === 'win32'
    ? resolve(repositoryRoot, 'core', '.venv', 'Scripts', 'python.exe')
    : resolve(repositoryRoot, 'core', '.venv', 'bin', 'python')

const result = spawnSync(
  pythonExecutable,
  [resolve(frontendDirectory, 'scripts', 'build_sidecar.py')],
  {
    cwd: repositoryRoot,
    stdio: 'inherit',
  },
)

if (result.error) {
  console.error(`Could not start the core Python environment: ${result.error}`)
  process.exit(1)
}

process.exit(result.status ?? 1)
