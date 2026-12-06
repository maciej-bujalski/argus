// @vitest-environment jsdom
import { renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { useFps } from '../src/hud/elementy'

describe('useFps', () => {
  it('przed pierwszym pomiarem daje 0, a nie zmyśloną wartość', () => {
    const { result } = renderHook(() => useFps())
    expect(result.current).toBe(0)
  })
})
