import { screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, it, expect, beforeEach, vi } from 'vitest'
import DatabaseWizard from '../components/DatabaseWizard'
import axios from 'axios'
import { renderWithLang } from './testUtils'

vi.mock('axios')

const column = { name: 'id', sql_type: 'integer', is_primary_key: true }

async function goToOperations(container) {
  const primary = () => [...container.querySelectorAll('.btn-primary')].at(-1)
  fireEvent.click(container.querySelector('input[value="sqlite"]'))
  fireEvent.change(container.querySelector('input.form-input'), { target: { value: 'C:/data/shop.db' } })
  fireEvent.click(primary())
  await waitFor(() => expect(screen.getByText('product')).toBeInTheDocument())
  container.querySelectorAll('.db-table-card input').forEach(box => fireEvent.click(box))
  fireEvent.click(primary())
  await waitFor(() => expect(container.querySelector('.db-ops-grid')).toBeInTheDocument())
}

describe('DatabaseWizard operations step', () => {
  beforeEach(() => {
    axios.post.mockImplementation(url => Promise.resolve({
      data: url.endsWith('/connect')
        ? { tables: ['product', 'orders'].map(n => ({ schema: 'main', table_name: n, full_name: n })) }
        : url.endsWith('/schema')
          ? { schema: { product: [column], orders: [column] } }
          : { service_name: 'My Shop', service_type: 'REST', methods: [], models: [] },
    }))
  })

  it('toggles an operation only on the clicked table and sends the result', async () => {
    const { container } = renderWithLang(<DatabaseWizard frameworks={{ soap: [], rest: [] }} onBack={() => {}} />)
    await goToOperations(container)

    const grids = () => container.querySelectorAll('.db-ops-grid')
    const checked = i => grids()[i].querySelectorAll('input:checked').length
    expect(grids()).toHaveLength(2)

    fireEvent.click(grids()[0].querySelector('input'))
    expect(checked(0)).toBe(4)
    expect(checked(1)).toBe(5)

    const name = container.querySelector('.card .form-input')
    fireEvent.change(name, { target: { value: 'My Shop' } })
    fireEvent.click([...container.querySelectorAll('.nav-buttons .btn-primary')].at(-1))

    await waitFor(() => expect(axios.post).toHaveBeenCalledTimes(3))
    const payload = axios.post.mock.calls[2][1]
    expect(payload.operations.product).toHaveLength(4)
    expect(payload.operations.orders).toHaveLength(5)
    expect(payload.namespace).toBe('http://example.com/my-shop')
  })
})
