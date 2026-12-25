import { charge, log } from "./billing"

export async function record(id) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await charge(id)
    } catch (error) { // WH012b
      log(error)
    }
  }
}
