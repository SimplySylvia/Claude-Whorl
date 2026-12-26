import { part as part1 } from './nofire/part1'
import { part as part2 } from './nofire/part2'
import { part as part3 } from './nofire/part3'
import { part as part4 } from './nofire/part4'
import { part as part5 } from './nofire/part5'
import { part as part6 } from './nofire/part6'
import { part as part7 } from './nofire/part7'
import { part as part8 } from './nofire/part8'
import { part as part9 } from './nofire/part9'
import { part as part10 } from './nofire/part10'
import { part as part11 } from './nofire/part11'
import { part as part12 } from './nofire/part12'
import { part as part13 } from './nofire/part13'
import { part as part14 } from './nofire/part14'
import { part as part15 } from './nofire/part15'
import { part as part16 } from './nofire/part16'

export const shop = () => [part1, part2, part3, part4, part5, part6, part7, part8, part9, part10, part11, part12, part13, part14, part15, part16]
// file: part1.ts to part16.ts
export const part = 1
// file: page1.ts to page14.ts
import { shop } from '../nofire'

export const page = () => shop()
// file: tests/page1.test.ts to page9.test.ts
import { shop } from '../../nofire'

test('a test does not count', () => shop())
// file: type1.ts to type9.ts
import { shop } from '../nofire'

export type Shop = typeof shop
// file: words.ts
export const word = 'many need this, and it needs none'
// file: reader1.ts to reader20.ts
import { word } from './words'

export const read = () => word
