import * as PIXI from 'pixi.js';

/**
 * Color mapping for particle effects by entity type.
 */
export const PARTICLE_COLORS: Record<string, string> = {
    // Player and player projectiles
    player: '#4444ff',
    projectile: '#4444ff',

    // Enemy projectiles
    enemy_projectile: '#ff4444',

    // Enemy types
    enemy_chaser: '#44ff44',
    enemy_shooter: '#ff8844',
    enemy_orbiter: '#aa44ff',
    enemy_turret: '#888888',
    enemy_tank: '#886644',

    // Items
    item: '#ffdd44',
    heart: '#ff6688',
    coin: '#ffcc00',
    bomb: '#88aa44',

    // Doors
    door: '#ffffff',
};

/**
 * Get particle color for an entity type.
 * @param entityType - Type of entity
 * @returns Hex color string
 */
export function getParticleColor(entityType: string): string {
    return PARTICLE_COLORS[entityType] || '#ffffff';
}

/** Emitter parameters for a particle effect. */
export interface EmitterTemplateConfig {
    lifetime: { min: number; max: number };
    frequency: number;
    emitterLifetime: number;
    maxParticles: number;
    addAtBack: boolean;
    speed: number;
    scaleStart: number;
    scaleEnd: number;
}

/**
 * Effect configuration data. Kept as plain data so tests and tools can inspect
 * particle counts/lifetimes without depending on an emitter library.
 */
export const EMITTER_CONFIGS = {
    /** Small particles behind moving projectiles */
    trail: {
        lifetime: { min: 0.12, max: 0.22 },
        frequency: 0.02,
        emitterLifetime: 0.08,
        maxParticles: 5,
        addAtBack: true,
        speed: 20,
        scaleStart: 0.35,
        scaleEnd: 0.1,
    },

    /** Dramatic burst on enemy death */
    explosion: {
        lifetime: { min: 0.4, max: 0.7 },
        frequency: 0.001,
        emitterLifetime: 0.08,
        maxParticles: 30,
        addAtBack: false,
        speed: 300,
        scaleStart: 0.8,
        scaleEnd: 0.05,
    },

    /** Small sparks on projectile impact */
    hitSpark: {
        lifetime: { min: 0.1, max: 0.25 },
        frequency: 0.001,
        emitterLifetime: 0.04,
        maxParticles: 8,
        addAtBack: false,
        speed: 180,
        scaleStart: 0.35,
        scaleEnd: 0.05,
    },

    /** Upward burst for heart pickup */
    heartPickup: {
        lifetime: { min: 0.5, max: 0.8 },
        frequency: 0.005,
        emitterLifetime: 0.15,
        maxParticles: 18,
        addAtBack: false,
        speed: 120,
        scaleStart: 0.5,
        scaleEnd: 0.05,
    },

    /** Coin sparkle pickup effect */
    coinPickup: {
        lifetime: { min: 0.3, max: 0.5 },
        frequency: 0.005,
        emitterLifetime: 0.12,
        maxParticles: 12,
        addAtBack: false,
        speed: 100,
        scaleStart: 0.4,
        scaleEnd: 0.1,
    },

    /** Upward burst for generic item pickup */
    sparkle: {
        lifetime: { min: 0.4, max: 0.6 },
        frequency: 0.01,
        emitterLifetime: 0.2,
        maxParticles: 15,
        addAtBack: false,
        speed: 100,
        scaleStart: 0.4,
        scaleEnd: 0.1,
    },

    /** Brief shimmer for door unlock */
    shimmer: {
        lifetime: { min: 0.2, max: 0.4 },
        frequency: 0.02,
        emitterLifetime: 0.3,
        maxParticles: 10,
        addAtBack: false,
        speed: 30,
        scaleStart: 0.3,
        scaleEnd: 0.5,
    },
} satisfies Record<string, EmitterTemplateConfig>;

type EmitterConfigKey = keyof typeof EMITTER_CONFIGS;

/**
 * Creates a small white circle texture for particles.
 * Returns null in non-browser environments (for testing).
 */
function createParticleTexture(): PIXI.Texture | null {
    if (typeof document === 'undefined') {
        return null;
    }

    try {
        const canvas = document.createElement('canvas');
        canvas.width = 16;
        canvas.height = 16;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
            return null;
        }
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(8, 8, 6, 0, Math.PI * 2);
        ctx.fill();
        return PIXI.Texture.from(canvas);
    } catch {
        return null;
    }
}

interface Particle {
    sprite: PIXI.Sprite;
    vx: number;
    vy: number;
    age: number;
    life: number;
    scaleStart: number;
    scaleEnd: number;
}

const MAX_PARTICLES = 400;

/**
 * Lightweight sprite-based particle manager for PixiJS v8.
 */
export class ParticleManager {
    private container: PIXI.Container;
    private particleTexture: PIXI.Texture | null;
    private active: Particle[] = [];
    private pool: PIXI.Sprite[] = [];

    constructor(container: PIXI.Container) {
        this.container = container;
        this.particleTexture = createParticleTexture();
    }

    /**
     * Spawn trail particles behind a projectile.
     */
    spawnTrail(x: number, y: number, entityType: string): void {
        const color = getParticleColor(entityType);
        this.burst(x, y, EMITTER_CONFIGS.trail, color, 1);
    }

    /**
     * Spawn dramatic death burst on enemy death.
     */
    spawnExplosion(x: number, y: number, entityType: string): void {
        const color = getParticleColor(entityType);
        this.burst(x, y, EMITTER_CONFIGS.explosion, color, 24);
    }

    /**
     * Spawn small impact sparks on projectile hit.
     */
    spawnHitSpark(x: number, y: number, entityType: string): void {
        const color = getParticleColor(entityType);
        this.burst(x, y, EMITTER_CONFIGS.hitSpark, color, 8);
    }

    /**
     * Spawn heart pickup effect (pink/red upward burst).
     */
    spawnHeartPickup(x: number, y: number): void {
        this.burst(x, y, EMITTER_CONFIGS.heartPickup, PARTICLE_COLORS.heart, 14);
    }

    /**
     * Spawn coin pickup effect (gold sparkle).
     */
    spawnCoinPickup(x: number, y: number): void {
        this.burst(x, y, EMITTER_CONFIGS.coinPickup, PARTICLE_COLORS.coin, 10);
    }

    /**
     * Spawn sparkle particles on generic item pickup.
     */
    spawnSparkle(x: number, y: number): void {
        this.burst(x, y, EMITTER_CONFIGS.sparkle, PARTICLE_COLORS.item, 12);
    }

    /**
     * Spawn shimmer particles on door unlock.
     */
    spawnShimmer(x: number, y: number): void {
        this.burst(x, y, EMITTER_CONFIGS.shimmer, PARTICLE_COLORS.door, 8);
    }

    /**
     * Update all active particles.
     */
    update(dt: number): void {
        const damping = Math.max(0, 1 - 2 * dt);
        for (let i = this.active.length - 1; i >= 0; i--) {
            const p = this.active[i];
            p.age += dt;
            if (p.age >= p.life) {
                this.release(p.sprite);
                this.active.splice(i, 1);
                continue;
            }
            const t = p.age / p.life;
            p.sprite.x += p.vx * dt;
            p.sprite.y += p.vy * dt;
            p.vx *= damping;
            p.vy *= damping;
            p.sprite.alpha = 1 - t;
            const scale = p.scaleStart + (p.scaleEnd - p.scaleStart) * t;
            p.sprite.scale.set(scale);
        }
    }

    private burst(x: number, y: number, config: EmitterTemplateConfig, color: string, count: number): void {
        if (!this.particleTexture) return;
        const n = Math.min(count, config.maxParticles);
        for (let i = 0; i < n; i++) {
            if (this.active.length >= MAX_PARTICLES) {
                const oldest = this.active.shift();
                if (oldest) this.release(oldest.sprite);
            }
            const sprite = this.acquire();
            if (!sprite) return;

            const angle = Math.random() * Math.PI * 2;
            const speed = config.speed * (0.4 + Math.random() * 0.8);
            const life = config.lifetime.min + Math.random() * (config.lifetime.max - config.lifetime.min);

            sprite.x = x;
            sprite.y = y;
            sprite.rotation = angle;
            sprite.alpha = 1;
            sprite.tint = color;
            sprite.scale.set(config.scaleStart);
            sprite.visible = true;

            this.active.push({
                sprite,
                vx: Math.cos(angle) * speed,
                vy: Math.sin(angle) * speed,
                age: 0,
                life,
                scaleStart: config.scaleStart,
                scaleEnd: config.scaleEnd,
            });
        }
    }

    private acquire(): PIXI.Sprite | null {
        if (!this.particleTexture) return null;
        const pooled = this.pool.pop();
        if (pooled) return pooled;
        const sprite = new PIXI.Sprite(this.particleTexture);
        sprite.anchor.set(0.5);
        this.container.addChild(sprite);
        return sprite;
    }

    private release(sprite: PIXI.Sprite): void {
        sprite.visible = false;
        this.pool.push(sprite);
    }
}
