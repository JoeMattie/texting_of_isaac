// web/src/__tests__/ui.test.ts
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { UIManager } from '../ui';

describe('UIManager connection banner', () => {
    let container: HTMLElement;
    let ui: UIManager;
    let banner: HTMLElement;

    beforeEach(() => {
        container = document.createElement('div');
        document.body.appendChild(container);
        ui = new UIManager(container, {
            onPlay: () => {},
            onSpectate: () => {},
            onJoinSession: () => {},
        });
        banner = container.querySelector('.connection-banner') as HTMLElement;
    });

    afterEach(() => {
        ui.destroy();
        container.remove();
    });

    it('creates a hidden connection banner', () => {
        expect(banner).not.toBeNull();
        expect(banner.style.display).toBe('none');
    });

    it('shows disconnected banner on showDisconnected', () => {
        ui.showDisconnected();
        expect(banner.style.display).toBe('block');
        expect(banner.textContent).toContain('DISCONNECTED');
    });

    it('hides banner once a new session is established', () => {
        ui.showDisconnected();
        ui.updateSessionInfo({ sessionId: 'abc', role: 'player', status: 'connected' });
        expect(banner.style.display).toBe('none');
    });

    it('shows error text on showError', () => {
        const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
        ui.showError('Connection error');
        expect(banner.style.display).toBe('block');
        expect(banner.textContent).toContain('Connection error');
        spy.mockRestore();
    });
});
