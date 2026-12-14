import { Component, type ReactNode } from 'react'
import { Button, buttonClass } from './ui'

/** The last resort: a crash while drawing a screen shows this, never a blank page (NFR-REL-3). */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main role="alert" className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center px-6 text-center">
        <h1 className="text-2xl font-semibold">This page stopped working</h1>
        <p className="mt-2 text-control text-fg-2">
          Reload to try again. If it keeps happening, tell us from Help &amp; support.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Button onClick={() => window.location.reload()}>Reload</Button>
          {/* A full page load, so the app starts afresh. */}
          <a href="/" className={buttonClass('secondary')}>
            Go home
          </a>
        </div>
      </main>
    )
  }
}
