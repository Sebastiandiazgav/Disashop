import '@testing-library/jest-dom'

// Mock scrollIntoView (not available in jsdom)
Element.prototype.scrollIntoView = () => {}

// Mock window.webkitSpeechRecognition
Object.defineProperty(window, 'webkitSpeechRecognition', { value: undefined })
Object.defineProperty(window, 'SpeechRecognition', { value: undefined })
