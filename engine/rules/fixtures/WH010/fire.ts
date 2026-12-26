// Files that need each other once they run.
import { Base, total } from './fire/base' // WH010
import { price } from './fire/price'

export class Cart extends Base {
  sum() {
    return total(this) + price(this)
  }
}
// file: base.ts
import { Cart } from '../fire'

export class Base {}
export const total = (cart) => (cart instanceof Cart ? 1 : 0)
// file: price.ts
export const price = (cart) => cart.price
// file: menu.ts
import { open } from './item'

export function menu() {
  return open()
}
// file: item.ts
export * from './list' // WH010
// file: list.ts
import { menu } from './menu'

export function open() {
  return menu
}
// file: orders.service.ts
import { Injectable } from '@nestjs/common'
import { UsersService } from './users.service' // WH010

@Injectable()
export class OrdersService {
  constructor(private readonly users: UsersService) {}
}
// file: users.service.ts
import { Injectable, Inject, forwardRef } from '@nestjs/common'
import { OrdersService } from './orders.service'

@Injectable()
export class UsersService {
  constructor(@Inject(forwardRef(() => OrdersService)) private readonly orders: OrdersService) {}
}
