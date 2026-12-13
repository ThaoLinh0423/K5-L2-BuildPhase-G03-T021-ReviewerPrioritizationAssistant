import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const frontendDir = path.resolve(__dirname, '..')
const src = path.join(frontendDir, 'node_modules', '@techstark', 'opencv-js', 'dist', 'opencv.js')
const destDir = path.join(frontendDir, 'public', 'vendor')
const dest = path.join(destDir, 'opencv.js')

if (!fs.existsSync(src)) {
  throw new Error(`Missing OpenCV.js source at ${src}. Run npm install first.`)
}

fs.mkdirSync(destDir, { recursive: true })
const srcStat = fs.statSync(src)
const needsCopy = !fs.existsSync(dest) || fs.statSync(dest).size !== srcStat.size
if (needsCopy) {
  fs.copyFileSync(src, dest)
  console.log(`Synced OpenCV.js (${srcStat.size} bytes) -> ${path.relative(frontendDir, dest)}`)
}
