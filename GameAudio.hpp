#pragma once
#include "Combat.hpp"
#include <SFML/Audio.hpp>
#include <array>
#include <list>
#include <set>

class GameAudio {
    struct Voice {
        sf::Sound sound;
        float baseVolume = 100.f;
        explicit Voice(const sf::SoundBuffer& buffer) : sound(buffer) {}
    };
    std::array<sf::SoundBuffer, 6> buffers;
    std::list<Voice> voices;
    std::map<std::uint64_t, Voice> fuses;
    float masterGain = 1.f;
    static constexpr std::size_t maxVoices = 64;

    static float volume(float x, float y, float px, float py) {
        return 75.f / (1.f + 0.18f * std::hypot(x - px, y - py));
    }
public:
    void setVolume(int percent) {
        masterGain = std::clamp(percent, 0, 100) / 100.f;

        for (auto& voice : voices) voice.sound.setVolume(voice.baseVolume * masterGain);
        for (auto& entry : fuses) entry.second.sound.setVolume(entry.second.baseVolume * masterGain);
    }
    bool load(const std::filesystem::path& directory, std::string& error) {
        const std::array<const char*, 6> names = {
            "revolver.wav", "shotgun.wav", "sniper.wav", "knife.wav", "explosion.wav", "fuse.wav"
        };
        reset();
        voices.clear();
        for (std::size_t i = 0; i < names.size(); ++i) {
            if (!buffers[i].loadFromFile(directory / names[i])) {
                error = "Cannot load sound: " + (directory / names[i]).string();
                return false;
            }
        }

        for (std::size_t i = 0; i < maxVoices; ++i)
            voices.emplace_back(buffers[i % buffers.size()]);
        return true;
    }
    void reset() {
        fuses.clear();
        for (auto& voice : voices) {
            if (voice.sound.getStatus() != sf::SoundSource::Status::Stopped)
                voice.sound.stop();
        }
    }
    void setPaused(bool paused) {
        const auto apply = [paused](sf::Sound& sound) {
            if (paused && sound.getStatus() == sf::SoundSource::Status::Playing) sound.pause();
            else if (!paused && sound.getStatus() == sf::SoundSource::Status::Paused) sound.play();
        };
        for (auto& voice : voices) apply(voice.sound);
        for (auto& entry : fuses) apply(entry.second.sound);
    }
    void update(Combat& combat, float px, float py) {
        for (const auto& event : combat.soundEvents) {
            const auto& buffer = buffers[static_cast<std::size_t>(event.sound)];
            auto slot = std::find_if(voices.begin(), voices.end(), [&](const auto& voice) {
                return voice.sound.getStatus() == sf::SoundSource::Status::Stopped &&
                       &voice.sound.getBuffer() == &buffer;
            });
            if (slot == voices.end())
                slot = std::find_if(voices.begin(), voices.end(), [](const auto& voice) {
                    return voice.sound.getStatus() == sf::SoundSource::Status::Stopped;
                });
            if (slot == voices.end()) slot = voices.begin();
            if (slot == voices.end()) continue;
            voices.splice(voices.end(), voices, slot);
            auto& voice = voices.back();
            if (&voice.sound.getBuffer() != &buffer) voice.sound.setBuffer(buffer);
            voice.baseVolume = event.player ? 85.f : volume(event.x, event.y, px, py);
            voice.sound.setVolume(voice.baseVolume * masterGain);
            voice.sound.play();
        }
        combat.soundEvents.clear();
        std::set<std::uint64_t> burning;
        for (const auto& dynamite : combat.dynamites) {
            if (dynamite.fuse <= 0 || combat.hp <= 0) continue;
            burning.insert(dynamite.soundId);
            auto [it, inserted] = fuses.try_emplace(dynamite.soundId, buffers[5]);
            it->second.baseVolume = volume(dynamite.x, dynamite.y, px, py) * 0.45f;
            it->second.sound.setVolume(it->second.baseVolume * masterGain);
            if (inserted) {
                it->second.sound.setLooping(true);
                it->second.sound.play();
            }
        }
        for (auto it = fuses.begin(); it != fuses.end();) {
            if (!burning.count(it->first)) it = fuses.erase(it);
            else ++it;
        }
    }
};
