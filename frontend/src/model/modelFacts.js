// Research architecture and product areas; these do not describe trained category coverage.
export const pipeline = Object.freeze([
  'RGB image', 'CNN image features', '3D feature representation',
  'Mesh refinement', 'Geometry validation', 'Interactive 3D viewer',
])

export const trainedCategories = Object.freeze([
  'Shoes', 'Smartphones', 'Headphones', 'Speakers', 'Lamps',
  'Handbags', 'Backpacks', 'Watches', 'Mugs', 'Chairs',
].map((label) => Object.freeze({ id: label.toLowerCase(), label })))

export const stages = Object.freeze([
  Object.freeze({ number: '01', heading: 'Establish the coarse form', description: 'The original research design begins with a coarse object representation.' }),
  Object.freeze({ number: '02', heading: 'Refine the silhouette', description: 'A later research stage refines the object silhouette and visible structure.' }),
  Object.freeze({ number: '03', heading: 'Complete the research pipeline', description: 'The historical pipeline further refines the mesh; this diagram is not a live prediction.' }),
])

export const metrics = Object.freeze([
  Object.freeze({ label: 'Image analysis', value: 'CNN', description: 'The intended research architecture extracts visual features from an input image.' }),
  Object.freeze({ label: 'Geometry', value: '3D mesh', description: 'The research pipeline explores progressively refined surface geometry.' }),
  Object.freeze({ label: 'Live output', value: 'Variable', description: 'The current reconstruction service returns meshes with input-dependent geometry counts.' }),
])

export const researchStatus = 'This diagram describes the Pixel3Mesh research architecture for future training; it is not a visualization of a live prediction.'
