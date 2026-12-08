"""One Mountain Car episode with a random agent, using the standard Gymnasium loop."""
from pathlib import Path

import gymnasium as gym
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "00-fundamentals" / "images"
OUT.mkdir(parents=True, exist_ok=True)

env = gym.make("MountainCar-v0", render_mode="rgb_array")
env.action_space.seed(7)
observation, info = env.reset(seed=7)
Image.fromarray(env.render()).save(OUT / "real-mountain-car-start.png")
print(f"Gymnasium {gym.__version__}, MountainCar-v0")
print(f"observation space: {env.observation_space}")
print(f"action space:      {env.action_space}   (0 push left, 1 do nothing, 2 push right)")
print(f"first observation: position {observation[0]:.3f}, velocity {observation[1]:.3f}")

total, steps, terminated, truncated = 0.0, 0, False, False
while not (terminated or truncated):
    action = env.action_space.sample()          # a random policy
    observation, reward, terminated, truncated, info = env.step(action)
    total += reward
    steps += 1
    if steps in (1, 2, 3):
        print(f"step {steps}: action {action}  reward {reward}  position {observation[0]:.3f}")
print(f"episode over after {steps} steps: terminated={terminated} truncated={truncated}")
print(f"total reward {total}  (the car never reached the flag)")
env.close()
