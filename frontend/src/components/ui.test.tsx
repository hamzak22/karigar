import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { plumber } from '../test/data'
import { CategoryPill, Stars } from './ui'

test('REQ-UI-2 REQ-CAT-5 a trade shows its icon, English and Roman Urdu', () => {
  const { container } = render(<CategoryPill category={plumber} />)
  expect(container.querySelector('svg')).toBeInTheDocument()
  expect(container).toHaveTextContent('Plumber · Nalkay wala')
})

test('BR-13 a rating is shown to one decimal with its count', () => {
  const { container } = render(<Stars rating={4.33} count={3} />)
  expect(container).toHaveTextContent('4.3(3)')
})

test('a worker without reviews has no rating, not a zero', () => {
  render(<Stars rating={0} count={0} />)
  expect(screen.getByText('No reviews yet')).toBeInTheDocument()
})
