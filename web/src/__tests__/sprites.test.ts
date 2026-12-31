// web/src/__tests__/sprites.test.ts
import { describe, it, expect, vi } from 'vitest';
import { SpriteManager, resolveEntityType } from '../sprites';

vi.mock('pixi.js', () => {
    const names = [
        'player', 'enemy_chaser', 'enemy_shooter', 'enemy_orbiter', 'enemy_turret', 'enemy_tank',
        'boss_A', 'boss_B', 'boss_C', 'projectile_player', 'projectile_enemy', 'trapdoor',
        'door_open', 'door_locked', 'wall', 'obstacle', 'floor', 'unknown',
        'heart', 'heart_half', 'coin', 'bomb', 'item', 'powerup',
    ];
    const textures: Record<string, unknown> = {};
    for (const name of names) {
        textures[name] = { baseTexture: { scaleMode: -1 }, frameName: name };
    }
    return {
        Assets: {
            load: vi.fn(async () => ({ textures })),
        },
        SCALE_MODES: { NEAREST: 1 },
        Texture: {
            from: vi.fn((source: unknown) => ({ source })),
        },
    };
});

describe('resolveEntityType', () => {
    it('keeps known server entity types unchanged', () => {
        expect(resolveEntityType('player')).toBe('player');
        expect(resolveEntityType('enemy_tank')).toBe('enemy_tank');
        expect(resolveEntityType('enemy_projectile')).toBe('enemy_projectile');
        expect(resolveEntityType('projectile')).toBe('projectile');
        expect(resolveEntityType('boss_A')).toBe('boss_A');
        expect(resolveEntityType('boss_B')).toBe('boss_B');
        expect(resolveEntityType('boss_C')).toBe('boss_C');
        expect(resolveEntityType('trapdoor')).toBe('trapdoor');
        expect(resolveEntityType('heart')).toBe('heart');
        expect(resolveEntityType('coin')).toBe('coin');
        expect(resolveEntityType('bomb')).toBe('bomb');
        expect(resolveEntityType('item')).toBe('item');
    });

    it('falls back unknown enemy and boss variants to base sprites', () => {
        expect(resolveEntityType('enemy_glutton')).toBe('enemy_chaser');
        expect(resolveEntityType('enemy_hoarder')).toBe('enemy_chaser');
        expect(resolveEntityType('enemy_sentinel')).toBe('enemy_chaser');
        expect(resolveEntityType('boss_D')).toBe('boss_A');
    });

    it('falls back truly unknown types to unknown', () => {
        expect(resolveEntityType('???')).toBe('unknown');
    });
});

describe('SpriteManager aliases', () => {
    it('resolves server entity types to atlas textures', async () => {
        const manager = new SpriteManager();
        await manager.load();

        expect(manager.isLoaded()).toBe(true);

        // Enemy projectile alias -> projectile_enemy atlas frame
        expect(manager.getTexture('enemy_projectile')).not.toBeNull();
        expect(manager.getTexture('enemy_projectile')).toBe(manager.getTexture('projectile_enemy'));

        // Player projectile alias -> projectile_player atlas frame
        expect(manager.getTexture('projectile')).not.toBeNull();
        expect(manager.getTexture('projectile')).toBe(manager.getTexture('projectile_player'));

        // Door alias -> door_open atlas frame
        expect(manager.getTexture('door')).toBe(manager.getTexture('door_open'));

        // Bosses, trapdoor and pickups resolve directly
        for (const type of ['boss_A', 'boss_B', 'boss_C', 'trapdoor', 'heart', 'coin', 'bomb', 'item'] as const) {
            expect(manager.getTexture(type)).not.toBeNull();
        }
    });
});
