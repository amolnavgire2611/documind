// Author: Amol Navgire
import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { errorMessage } from '../utils/errors'

describe('smoke', () => {
  it('renders text', () => {
    render(<div>Hello DocuMind</div>)
    expect(screen.getByText('Hello DocuMind')).toBeInTheDocument()
  })

  it('formats structured API validation details as readable text', () => {
    const error = {
      isAxiosError: true,
      response: { data: { detail: [{ msg: 'Email is invalid' }, { msg: 'Password is too short' }] } },
    }

    expect(errorMessage(error, 'Request failed')).toBe('Email is invalid. Password is too short')
  })
})
