// Files that only seem to need each other.
import { Cart } from './nofire/cart'
import type { Order } from './nofire/order'
import { Item } from './nofire/item'
import { settings } from './nofire/settings'

export interface Shop {
  cart: Cart
  order: Order
  items: Item[]
  settings: typeof settings
}

export const shop = () => new Cart()
export const names = ['a']
// file: cart.ts
import { Shop } from '../nofire'

export class Cart {
  shop?: Shop
}
// file: order.ts
import { shop } from '../nofire'

export type Order = string
export const order = () => shop()
// file: item.ts
import { names } from '../nofire'

export type Item = string
export const item = names[0]
// file: settings.ts
import { names } from '../nofire'

export const settings = { names }
// file: dialog.ts
export async function dialog() {
  const { page } = await import('./page')
  return page()
}
// file: page.ts
import { dialog } from './dialog'

export const page = () => dialog()
