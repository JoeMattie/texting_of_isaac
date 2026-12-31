// web/src/__tests__/renderer.test.ts
import { describe, it, expect, vi, beforeEach, type Mock } from 'vitest';

vi.mock('pixi.js', () => {
    class Anchor {
        x = 0;
        y = 0;
        set(x: number, y: number = x) {
            this.x = x;
            this.y = y;
        }
    }

    class Container {
        children: unknown[] = [];
        addChild(child: unknown) {
            this.children.push(child);
            return child;
        }
        addChildAt(child: unknown, index: number) {
            this.children.splice(index, 0, child);
            return child;
        }
        removeChild(child: unknown) {
            const idx = this.children.indexOf(child);
            if (idx >= 0) this.children.splice(idx, 1);
            return child;
        }
        removeChildren() {
            const removed = [...this.children];
            this.children.length = 0;
            return removed;
        }
    }

    class Sprite {
        anchor = new Anchor();
        x = 0;
        y = 0;
        scale = { set: () => {} };
        rotation = 0;
        alpha = 1;
        pivot = { y: 0 };
        destroyed = false;
        constructor(public texture: unknown) {}
        destroy() {
            this.destroyed = true;
        }
    }

    return {
        Container,
        Sprite,
        Application: class {},
    };
});

import * as PIXI from 'pixi.js';
import { GameRenderer } from '../renderer';
import { SpriteManager, EntityType } from '../sprites';
import { LevelSpriteManager, LevelSpriteKey } from '../levelSprites';
import { GameState } from '../network';

function makeState(overrides: Partial<GameState> = {}): GameState {
    return {
        frame: { width: 60, height: 20 },
        entities: [],
        player: null,
        ui: {
            currency: { coins: 0, bombs: 0 },
            health: { current: 3, max: 3 },
            items: [],
        },
        room: {
            position: [0, 0],
            doors: [],
        },
        ...overrides,
    };
}

describe('GameRenderer', () => {
    let spriteGetTexture: Mock;
    let levelGetTexture: Mock;
    let renderer: GameRenderer;
    let container: PIXI.Container;

    beforeEach(() => {
        spriteGetTexture = vi.fn((type: EntityType) => ({ type }) as unknown as PIXI.Texture);
        levelGetTexture = vi.fn((key: LevelSpriteKey) => ({ key }) as unknown as PIXI.Texture);

        const spriteManager = {
            isLoaded: () => true,
            getTexture: spriteGetTexture,
        } as unknown as SpriteManager;

        const levelSprites = {
            isLoaded: () => true,
            getTexture: levelGetTexture,
        } as unknown as LevelSpriteManager;

        container = new PIXI.Container();
        renderer = new GameRenderer(
            {} as PIXI.Application,
            spriteManager,
            levelSprites,
            container,
        );
    });

    it('renders doors from room.doors types into background tiles', () => {
        const state = makeState({
            room: {
                position: [0, 0],
                doors: [
                    { id: 1, type: 'door_north', components: { door: { direction: 'north', locked: true } } },
                    { id: 2, type: 'door_south', components: { door: { direction: 'south', locked: false } } },
                ],
            },
        });

        renderer.render(state);

        const requestedKeys = levelGetTexture.mock.calls.map(call => call[0]);
        expect(requestedKeys).toContain('door_north_locked');
        expect(requestedKeys).toContain('door_south_open');
    });

    it('falls back to components.door.direction when door type is generic', () => {
        const state = makeState({
            room: {
                position: [0, 0],
                doors: [
                    { id: 1, type: 'door', components: { door: { direction: 'east', locked: true } } },
                    { id: 2, type: 'door', components: { door: { direction: 'west', locked: false } } },
                ],
            },
        });

        renderer.render(state);

        const requestedKeys = levelGetTexture.mock.calls.map(call => call[0]);
        expect(requestedKeys).toContain('door_east_locked');
        expect(requestedKeys).toContain('door_west_open');
    });

    it('does not create standalone sprites for door entities', () => {
        const state = makeState({
            entities: [
                { id: 1, type: 'door', components: { position: { x: 30, y: 0 } } },
                { id: 2, type: 'player', components: { position: { x: 10, y: 10 } } },
            ],
            room: {
                position: [0, 0],
                doors: [{ id: 1, type: 'door_north', components: { door: { direction: 'north', locked: false } } }],
            },
        });

        renderer.render(state);

        expect(renderer.getEntitySprites().has(1)).toBe(false);
        expect(renderer.getEntitySprites().has(2)).toBe(true);
        expect(spriteGetTexture).not.toHaveBeenCalledWith('door');
    });

    it('resolves server entity types including projectiles and bosses', () => {
        const state = makeState({
            entities: [
                { id: 1, type: 'projectile', components: { position: { x: 5, y: 5 } } },
                { id: 2, type: 'enemy_projectile', components: { position: { x: 6, y: 5 } } },
                { id: 3, type: 'boss_A', components: { position: { x: 30, y: 10 } } },
                { id: 4, type: 'boss_B', components: { position: { x: 30, y: 10 } } },
                { id: 5, type: 'boss_C', components: { position: { x: 30, y: 10 } } },
                { id: 6, type: 'trapdoor', components: { position: { x: 30, y: 10 } } },
                { id: 7, type: 'enemy_glutton', components: { position: { x: 20, y: 5 } } },
            ],
        });

        renderer.render(state);

        const requestedTypes = spriteGetTexture.mock.calls.map(call => call[0]);
        expect(requestedTypes).toEqual([
            'projectile',
            'enemy_projectile',
            'boss_A',
            'boss_B',
            'boss_C',
            'trapdoor',
            'enemy_chaser',
        ]);
        expect(renderer.getEntitySprites().size).toBe(7);
    });

    it('redraws background when door locked state changes', () => {
        const lockedState = makeState({
            room: {
                position: [0, 0],
                doors: [{ id: 1, type: 'door_north', components: { door: { direction: 'north', locked: true } } }],
            },
        });
        const unlockedState = makeState({
            room: {
                position: [0, 0],
                doors: [{ id: 1, type: 'door_north', components: { door: { direction: 'north', locked: false } } }],
            },
        });

        renderer.render(lockedState);
        const callsAfterFirst = levelGetTexture.mock.calls.length;

        renderer.render(lockedState);
        expect(levelGetTexture.mock.calls.length).toBe(callsAfterFirst);

        renderer.render(unlockedState);
        const unlockedKeys = levelGetTexture.mock.calls.slice(callsAfterFirst).map(call => call[0]);
        expect(unlockedKeys).toContain('door_north_open');
    });
});
