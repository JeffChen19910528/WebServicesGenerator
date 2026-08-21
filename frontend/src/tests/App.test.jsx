import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import App from '../App'
import axios from 'axios'

vi.mock('axios')

const mockFrameworksResponse = {
  data: {
    soap: [{ id: 'soap-java-spring-ws', label: 'Java (Spring-WS)' }],
    rest: [{ id: 'rest-python-fastapi', label: 'Python (FastAPI)' }]
  }
}

beforeEach(() => {
  // Provide a default resolved value for the frameworks fetch.
  // Individual tests can override this before rendering.
  axios.get.mockResolvedValue(mockFrameworksResponse)
  // Suppress jsdom URL API warnings from DownloadPanel
  vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:mock')
  vi.spyOn(window.URL, 'revokeObjectURL').mockReturnValue(undefined)
})

afterEach(() => {
  vi.restoreAllMocks()
})

// Helper: render App and enter Manual Setup mode (the wizard used by the rest of these tests)
function renderApp() {
  const utils = render(<App />)
  fireEvent.click(screen.getByRole('button', { name: /manual setup/i }))
  return utils
}

// Helper: click Next n times
function clickNext(times = 1) {
  for (let i = 0; i < times; i++) {
    fireEvent.click(screen.getByRole('button', { name: /next/i }))
  }
}

// Helper: get Previous button (label includes arrow in zh-TW and en)
function getPrevButton() {
  return screen.getByRole('button', { name: /previous|上一步/i })
}

describe('App', () => {
  describe('initial render', () => {
    it('renders the page heading', async () => {
      renderApp()
      expect(screen.getByText('Web Services Generator')).toBeInTheDocument()
    })

    it('renders the subtitle', async () => {
      renderApp()
      expect(
        screen.getByText(/define your service and generate production-ready code/i)
      ).toBeInTheDocument()
    })

    it('renders step 1 (BasicInfo) by default', async () => {
      renderApp()
      // BasicInfo renders a card with "Basic Service Information" heading
      expect(screen.getByText(/basic service information/i)).toBeInTheDocument()
    })

    it('renders the StepIndicator', async () => {
      renderApp()
      // StepIndicator renders step labels
      expect(screen.getByText('Basic Info')).toBeInTheDocument()
      expect(screen.getByText('Methods')).toBeInTheDocument()
      expect(screen.getByText('Data Models')).toBeInTheDocument()
      expect(screen.getByText('Frameworks')).toBeInTheDocument()
      expect(screen.getByText('Download')).toBeInTheDocument()
    })

    it('renders the Next button on step 1', async () => {
      renderApp()
      expect(screen.getByRole('button', { name: /next/i })).toBeInTheDocument()
    })

    it('Previous button is disabled on step 1', async () => {
      renderApp()
      const prevButton = screen.getByRole('button', { name: /previous/i })
      expect(prevButton).toBeDisabled()
    })
  })

  describe('framework fetch on mount', () => {
    it('calls axios.get with /api/frameworks on mount', async () => {
      renderApp()
      await waitFor(() =>
        expect(axios.get).toHaveBeenCalledWith('/api/frameworks')
      )
    })

    it('calls axios.get exactly once on mount', async () => {
      renderApp()
      await waitFor(() => expect(axios.get).toHaveBeenCalledTimes(1))
    })

    it('handles framework fetch failure gracefully', async () => {
      axios.get.mockRejectedValueOnce(new Error('Network Error'))
      renderApp()
      // Navigate to step 4 to see the error message from FrameworkSelector
      await waitFor(() => expect(axios.get).toHaveBeenCalledTimes(1))
      clickNext() // step 2
      clickNext() // step 3
      clickNext() // step 4
      expect(
        await screen.findByText(/failed to load frameworks/i)
      ).toBeInTheDocument()
    })
  })

  describe('step navigation', () => {
    it('clicking Next advances from step 1 to step 2 (MethodBuilder)', async () => {
      renderApp()
      clickNext()
      expect(screen.getByText(/service methods/i)).toBeInTheDocument()
    })

    it('clicking Next twice shows step 3 (ModelBuilder)', async () => {
      renderApp()
      clickNext(2)
      // "Data Models" appears in both step label and section heading; check at least one
      expect(screen.getAllByText(/data models/i).length).toBeGreaterThan(0)
      expect(screen.getByText(/define reusable data structures/i)).toBeInTheDocument()
    })

    it('clicking Next three times shows step 4 (FrameworkSelector)', async () => {
      renderApp()
      clickNext(3)
      expect(screen.getByText(/select frameworks/i)).toBeInTheDocument()
    })

    it('clicking Next four times shows step 5 (DownloadPanel)', async () => {
      renderApp()
      clickNext(4)
      expect(screen.getByText(/generate & download/i)).toBeInTheDocument()
    })

    it('Next button is not rendered on step 5', async () => {
      renderApp()
      clickNext(4)
      expect(screen.queryByRole('button', { name: /next/i })).not.toBeInTheDocument()
    })

    it('clicking Previous from step 2 goes back to step 1 (BasicInfo)', async () => {
      renderApp()
      clickNext()
      // Now on step 2; click Previous
      fireEvent.click(screen.getByRole('button', { name: /previous/i }))
      expect(screen.getByText(/basic service information/i)).toBeInTheDocument()
    })

    it('clicking Previous from step 3 goes back to step 2 (MethodBuilder)', async () => {
      renderApp()
      clickNext(2)
      fireEvent.click(screen.getByRole('button', { name: /previous/i }))
      expect(screen.getByText(/service methods/i)).toBeInTheDocument()
    })

    it('Previous button is enabled on step 2', async () => {
      renderApp()
      clickNext()
      expect(screen.getByRole('button', { name: /previous/i })).not.toBeDisabled()
    })

    it('Previous button is enabled on step 5', async () => {
      renderApp()
      clickNext(4)
      expect(screen.getByRole('button', { name: /previous/i })).not.toBeDisabled()
    })
  })

  describe('step indicator updates with navigation', () => {
    it('step 1 has "active" class when on step 1', async () => {
      const { container } = renderApp()
      const stepItems = container.querySelectorAll('.step-item')
      expect(stepItems[0]).toHaveClass('active')
    })

    it('step 2 has "active" class after clicking Next once', async () => {
      const { container } = renderApp()
      clickNext()
      const stepItems = container.querySelectorAll('.step-item')
      expect(stepItems[1]).toHaveClass('active')
    })

    it('step 1 has "completed" class after advancing to step 2', async () => {
      const { container } = renderApp()
      clickNext()
      const stepItems = container.querySelectorAll('.step-item')
      expect(stepItems[0]).toHaveClass('completed')
    })

    it('step 5 has "active" class after clicking Next four times', async () => {
      const { container } = renderApp()
      clickNext(4)
      const stepItems = container.querySelectorAll('.step-item')
      expect(stepItems[4]).toHaveClass('active')
    })
  })

  describe('service state persistence across steps', () => {
    it('service name typed in step 1 is reflected when returning to step 1', async () => {
      renderApp()
      // Type a service name on step 1
      fireEvent.change(screen.getByLabelText(/service name/i), {
        target: { value: 'PersistedService' }
      })
      // Go to step 2 and back
      clickNext()
      fireEvent.click(screen.getByRole('button', { name: /previous/i }))
      expect(screen.getByLabelText(/service name/i)).toHaveValue('PersistedService')
    })

    it('method added in step 2 persists when navigating away and back', async () => {
      renderApp()
      clickNext() // go to step 2
      fireEvent.click(screen.getByRole('button', { name: /add method/i }))
      clickNext() // go to step 3
      fireEvent.click(screen.getByRole('button', { name: /previous/i })) // back to step 2
      expect(screen.getByText(/method 1/i)).toBeInTheDocument()
    })
  })

  describe('FrameworkSelector receives loaded frameworks', () => {
    it('shows REST framework label on step 4 after fetch resolves', async () => {
      renderApp()
      await waitFor(() => expect(axios.get).toHaveBeenCalledTimes(1))
      clickNext(3) // advance to step 4
      expect(await screen.findByText('Python (FastAPI)')).toBeInTheDocument()
    })
  })
})
