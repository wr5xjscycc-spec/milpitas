from __future__ import annotations

import random

from echomind.schemas.gamification import PowerUpType, StarType

REWARD_MESSAGES: dict = {
    StarType.focus: ["✨ Amazing focus!", "🌟 You're glowing!", "💫 Super steady!"],
    StarType.speed: ["⚡ Lightning fast!", "🚀 Zoom zoom!", "💨 So speedy!"],
    StarType.streak: ["🔥 On fire!", "⭐ Keep going!", "🎯 Bullseye!"],
    StarType.brave: ["🦁 So brave!", "🏆 Challenge accepted!", "💪 Strong learner!"],
    StarType.comeback: ["🌈 Bounce back!", "💥 Never give up!", "🎉 You did it!"],
    StarType.lightning: ["⚡⚡ LIGHTNING!", "🌩️ Speed master!", "💫 Blink and done!"],
    StarType.double_tap: ["2️⃣ Double power!", "✌️ Two in a row!", "🎊 Double win!"],
    StarType.hat_trick: ["🎩 Hat trick!", "3️⃣ Three-peat!", "🌟🌟🌟 Triple star!"],
    StarType.zen: ["🧘 In the zone!", "🌊 Pure flow!", "☮️ Zen master!"],
    StarType.explorer_star: ["🗺️ Explorer!", "🔭 New world!", "🌍 Adventurer!"],
    StarType.bounce_back: ["🏀 Bounce back!", "💪 So strong!", "🌟 Came back!"],
    StarType.zone_ace: ["Perfect aim! First try!", "Zone Ace!", "Laser focus!"],
    StarType.cursor_explorer: ["Explorer badge!", "You found them all!", "Zone adventurer!"],
    StarType.hot_streak_zone: ["Triple perfect!", "Zone master streak!", "On fire!"],
    PowerUpType.double_stars: ["✨×2 Double stars!", "⭐⭐ Power up!", "🌟 Double magic!"],
    PowerUpType.shield: ["🛡️ Protected!", "💎 Shielded!", "🔰 Armor on!"],
    PowerUpType.star_magnet: ["🧲 Star magnet!", "💫 Magnet mode!", "⭐ Stars incoming!"],
    PowerUpType.rainbow_burst: ["🌈 RAINBOW!", "✨🌈✨ Magical!", "🎨 Rainbow burst!"],
    PowerUpType.time_warp: ["⏰ Time warp!", "🕐 Slowed down!", "⌛ Extra time!"],
}


def get_reward_message(reward_type: object) -> str:
    messages = REWARD_MESSAGES.get(reward_type, ["⭐ Amazing!"])
    return random.choice(messages)
