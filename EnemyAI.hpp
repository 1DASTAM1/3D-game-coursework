#pragma once
#include "DoorMap.hpp"
#include <SFML/System/Vector2.hpp>
#include <queue>

enum class EnemyState { Idle, Chase, Melee, Shoot, StrafeShoot, ThrowDynamite, Dead };

struct Enemy {
    float x = 0, y = 0, angle = 0, speed = 1.f, sightRange = 12.f, cooldown = 0;
    int hp = 75, typeId = 1, maxHp = 75, damage = 8;
    float fireInterval = 1.1f, reactionTime = 0.45f;
    float attackRange = 4.5f, windupTime = 0.3f;
    EnemyState state = EnemyState::Idle;
};

struct EnemyAction {
    float windup = 0, attack = 0, walkTime = 0, targetX = 0, targetY = 0;
    bool moving = false, alerted = false;
    float repathTimer = 0, strafeTimer = 1.2f;
    int strafeDirection = 1;
    std::vector<sf::Vector2f> path;
    std::size_t waypoint = 0;
};

inline EnemyState chooseEnemyState(const Enemy& enemy, bool visible, bool alerted,
                                  float distance, bool reachable) {
    if (enemy.hp <= 0) return EnemyState::Dead;
    if (enemy.typeId == 4) return visible ? EnemyState::Shoot : EnemyState::Idle;
    if (!alerted) return EnemyState::Idle;
    const float range = enemy.attackRange + (enemy.state == EnemyState::StrafeShoot ? 0.15f : 0.f);
    if (visible && distance <= range) {
        switch (enemy.typeId) {
            case 2: return EnemyState::Melee;
            case 3: return EnemyState::StrafeShoot;
            case 5: return EnemyState::ThrowDynamite;
            default: return EnemyState::Shoot;
        }
    }
    return reachable ? EnemyState::Chase : EnemyState::Idle;
}

inline bool enemyAttackState(EnemyState state) {
    return state == EnemyState::Melee || state == EnemyState::Shoot ||
           state == EnemyState::StrafeShoot || state == EnemyState::ThrowDynamite;
}

class EnemyNavigation {
public:
    static constexpr float radius = 0.20f;
    static bool clearSegment(const DoorMap& map, sf::Vector2f from, sf::Vector2f to) {
        const float distance = std::hypot(to.x - from.x, to.y - from.y);
        const int steps = std::max(1, int(std::ceil(distance / 0.08f)));
        for (int i = 0; i <= steps; ++i) {
            const float t = float(i) / steps;
            if (!map.canMoveTo(from.x + (to.x-from.x)*t, from.y + (to.y-from.y)*t, radius)) return false;
        }
        return true;
    }

    static std::vector<sf::Vector2f> findPath(const DoorMap& map, sf::Vector2f from, sf::Vector2f to) {
        if (clearSegment(map, from, to)) return {to};
        const int width = map.getWidth(), height = map.getHeight();
        const int sx = int(std::floor(from.x)), sy = int(std::floor(from.y));
        const int gx = int(std::floor(to.x)), gy = int(std::floor(to.y));
        if (!map.contains(sx, sy) || !map.contains(gx, gy)) return {};
        const int start = sy*width+sx, goal = gy*width+gx;
        auto center = [width](int cell) { return sf::Vector2f{cell%width+0.5f, cell/width+0.5f}; };
        if (!clearSegment(map, from, center(start))) return {};
        std::vector<int> parent(width*height, -1);
        std::queue<int> frontier;
        parent[start] = start;
        frontier.push(start);
        while (!frontier.empty() && parent[goal] == -1) {
            const int cell = frontier.front(); frontier.pop();
            for (auto [dx, dy] : {std::pair<int,int>{1,0}, {-1,0}, {0,1}, {0,-1}}) {
                const int nx = cell%width+dx, ny = cell/width+dy;
                if (!map.contains(nx, ny)) continue;
                const int next = ny*width+nx;
                if (parent[next] != -1 || !clearSegment(map, center(cell), center(next))) continue;
                parent[next] = cell;
                frontier.push(next);
            }
        }
        if (parent[goal] == -1) return {};
        std::vector<sf::Vector2f> path;
        for (int cell = goal; cell != start; cell = parent[cell]) path.push_back(center(cell));
        path.push_back(center(start));
        std::reverse(path.begin(), path.end());
        if (clearSegment(map, center(goal), to)) path.push_back(to);

        std::size_t first = 0;
        while (first+1 < path.size() && clearSegment(map, from, path[first+1])) ++first;
        path.erase(path.begin(), path.begin()+first);
        return path;
    }
};
