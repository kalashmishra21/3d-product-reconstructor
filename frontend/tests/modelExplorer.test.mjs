import test from 'node:test'
import assert from 'node:assert/strict'
import { metrics, pipeline, researchStatus, stages, trainedCategories } from '../src/model/modelFacts.js'
import { readFileSync } from 'node:fs'

test('Model Explorer identifies the Pixel3Mesh research pipeline and focus categories', () => {
  assert.deepEqual(pipeline, [
    'RGB image', 'CNN image features', '3D feature representation',
    'Mesh refinement', 'Geometry validation', 'Interactive 3D viewer',
  ])
  assert.equal(stages.length, 3)
  assert.ok(stages.every((stage) => stage.heading && stage.description && stage.vertices === undefined))
  assert.deepEqual(trainedCategories.map(({ label }) => label), [
    'Shoes', 'Smartphones', 'Headphones', 'Speakers', 'Lamps',
    'Handbags', 'Backpacks', 'Watches', 'Mugs', 'Chairs',
  ])
  assert.match(researchStatus, /future training/i)
})

test('Model Explorer distinguishes research information from live service readiness', () => {
  assert.deepEqual(metrics.map(({ value }) => value), ['CNN', '3D mesh', 'Variable'])
  const source = readFileSync(new URL('../src/pages/Model.jsx', import.meta.url), 'utf8')
  assert.match(source, /RESEARCH ARCHITECTURE/)
  assert.match(source, /RESEARCH VISUALIZATION.*NOT LIVE PREDICTED GEOMETRY/)
  assert.match(source, /E-commerce Focus Categories/)
  assert.match(source, /Reconstruction service is ready/)
  assert.match(source, /getTriposrReadiness/)
  assert.doesNotMatch(source, /VGG16|Pixel2Mesh|TripoSR inference|Macro F1|Macro Chamfer|ShapeNet category coverage/)
})
