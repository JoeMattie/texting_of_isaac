// web/src/ui.ts
import { HUD, HUDData } from './ui/HUD';
import { LandingPage, SessionListItem } from './ui/LandingPage';
import { SpectatorOverlay, SpectatorData } from './ui/SpectatorOverlay';
import { SessionInfo } from './network';

export interface UICallbacks {
    onPlay: () => void;
    onSpectate: () => void;
    onJoinSession: (sessionId: string) => void;
}

export class UIManager {
    private hud: HUD;
    private landingPage: LandingPage;
    private spectatorOverlay: SpectatorOverlay | null = null;
    private connectionBanner: HTMLElement;
    private container: HTMLElement;
    private isSpectator: boolean = false;

    constructor(container: HTMLElement, callbacks: UICallbacks) {
        this.container = container;

        // Create components
        this.hud = new HUD(container);
        this.hud.hide();

        this.landingPage = new LandingPage(container, {
            onPlay: callbacks.onPlay,
            onSpectate: callbacks.onSpectate,
            onJoinSession: callbacks.onJoinSession
        });

        // Lightweight status banner for disconnects/errors, sits above HUD & landing page
        this.connectionBanner = document.createElement('div');
        this.connectionBanner.className = 'connection-banner pixel-text pixel-border';
        this.connectionBanner.setAttribute('role', 'status');
        this.connectionBanner.style.cssText = `
            display: none;
            position: fixed;
            top: 12px;
            left: 50%;
            transform: translateX(-50%);
            z-index: 300;
            padding: 8px 16px;
            background: #400000;
            color: #ff6666;
            font-size: 10px;
            text-align: center;
            pointer-events: none;
        `;
        this.container.appendChild(this.connectionBanner);
        this.connectionBanner.style.display = 'none';
    }

    showLandingPage(): void {
        this.landingPage.show();
        this.hud.hide();
        this.spectatorOverlay?.hide();
    }

    showGame(isSpectator: boolean = false): void {
        this.isSpectator = isSpectator;
        this.landingPage.hide();
        this.hud.show();

        if (isSpectator) {
            if (!this.spectatorOverlay) {
                this.spectatorOverlay = new SpectatorOverlay(this.container);
            }
            this.spectatorOverlay.show();
        } else {
            this.spectatorOverlay?.hide();
        }
    }

    updateHUD(data: HUDData): void {
        this.hud.update(data);
    }

    updateSpectatorOverlay(data: SpectatorData): void {
        this.spectatorOverlay?.update(data);
    }

    showSessionList(sessions: SessionListItem[]): void {
        this.landingPage.showSessionList(sessions);
    }

    updateSessionInfo(info: SessionInfo): void {
        // A new session means we are connected again.
        this.hideDisconnected();
        console.log('Session info:', info);
    }

    showDisconnected(message: string = 'DISCONNECTED - RECONNECTING...'): void {
        this.connectionBanner.textContent = message;
        this.connectionBanner.style.display = 'block';
    }

    hideDisconnected(): void {
        this.connectionBanner.style.display = 'none';
    }

    showError(error: string): void {
        console.error('UI Error:', error);
        this.connectionBanner.textContent = `ERROR: ${error}`;
        this.connectionBanner.style.display = 'block';
    }

    destroy(): void {
        this.hud.destroy();
        this.landingPage.destroy();
        this.spectatorOverlay?.destroy();
        this.connectionBanner.remove();
    }
}

// Re-export types for convenience
export type { HUDData } from './ui/HUD';
export type { SessionListItem } from './ui/LandingPage';
export type { SpectatorData } from './ui/SpectatorOverlay';
