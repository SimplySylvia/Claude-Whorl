// A status that is set in one place with its time, and in another without.
export async function signContract(id) {
  await prisma.contract.update({ where: { id }, data: { status: 'SIGNED', signedAt: new Date() } })
}

export async function signForOffice(id) {
  await prisma.contract.update({ where: { id }, data: { status: ContractStatus.SIGNED } }) // WH039
}

export async function reopenContract(id) {
  await prisma.contract.update({ where: { id }, data: { status: 'OPEN', signedAt: null } })
}

export async function archiveFolder(id) {
  await pool.query("UPDATE folders SET state = 'archived', archived_at = now() WHERE id = $1", [id])
}

export async function archiveAll(owner) {
  await pool.query("UPDATE folders SET state = 'archived' WHERE owner = $1", [owner]) // WH039
}
