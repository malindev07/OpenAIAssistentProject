// Удалены интерфейсы браузерного STT

// WebSocket related types
export interface AISuggestion {
  id: string;
  content: string;
  timestamp: Date;
  type: 'suggestion' | 'error' | 'immediate';
  sessionId?: string;
}

export interface AppConfig {
  intervals: number[];
  shouldResetOnEnd: boolean;
  clientId: string;
}

export interface UserSession {
  id: string;
  startTime: Date;
  isActive: boolean;
  duration: number;
}
