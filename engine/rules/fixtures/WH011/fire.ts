import { part as part1 } from './fire/part1' // WH011
import { part as part2 } from './fire/part2'
import { part as part3 } from './fire/part3'
import { part as part4 } from './fire/part4'
import { part as part5 } from './fire/part5'
import { part as part6 } from './fire/part6'
import { part as part7 } from './fire/part7'
import { part as part8 } from './fire/part8'
import { part as part9 } from './fire/part9'
import { part as part10 } from './fire/part10'
import { part as part11 } from './fire/part11'
import { part as part12 } from './fire/part12'
import { part as part13 } from './fire/part13'
import { part as part14 } from './fire/part14'
import { part as part15 } from './fire/part15'
import { part as part16 } from './fire/part16'

export const shop = () => [part1, part2, part3, part4, part5, part6, part7, part8, part9, part10, part11, part12, part13, part14, part15, part16]
// file: part1.ts to part16.ts
export const part = 1
// file: page1.ts to page16.ts
import { shop } from '../fire'

export const page = () => shop()
