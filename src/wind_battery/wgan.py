'''
Temporal generator and discriminator for fixed-length weather windows.
'''

# Import required libraries
import torch
from torch import Tensor, nn
from torch.optim import Optimizer


class WeatherGenerator(nn.Module):
    '''
    Map latent noise to a sequence of standardized weather features.
    '''

    def __init__(self, *, latent_dim: int, window_hours: int, variable_count: int) -> None:
        super().__init__()


        if window_hours < 8 or window_hours % 8:
            raise ValueError('Window length must be a positive multiple of 8 hours.')

        coarse_steps = window_hours // 8

        # Generator network architecture
        self.generate = nn.Sequential(
            nn.Linear(latent_dim, 64 * coarse_steps),
            nn.Unflatten(1, (64, coarse_steps)),
            nn.ReLU(),
            # Each layer doubles the time axis to reach the requested window length
            nn.ConvTranspose1d(64, 64, kernel_size = 4, stride = 2, padding = 1),
            nn.ReLU(),
            nn.ConvTranspose1d(64, 32, kernel_size = 4, stride = 2, padding = 1),
            nn.ReLU(),
            nn.ConvTranspose1d(32, variable_count, kernel_size = 4, stride = 2, padding = 1)
        )


    def forward(self, noise: Tensor) -> Tensor:
        '''
        Return generated values shaped (batch, hours, variables).
        '''
        return self.generate(noise).transpose(1, 2)


class WeatherCritic(nn.Module):
    '''
    Assign one unrestricted score to each weather window.
    '''

    def __init__(self, *, window_hours: int, variable_count: int) -> None:
        super().__init__()

        self.score = nn.Sequential(
            nn.Conv1d(variable_count, 32, kernel_size = 4, stride = 2, padding = 1),
            nn.LeakyReLU(0.2),
            nn.Conv1d(32, 64, kernel_size = 4, stride = 2, padding = 1),
            nn.LeakyReLU(0.2),
            nn.Conv1d(64, 64, kernel_size = 4, stride = 2, padding = 1),
            nn.LeakyReLU(0.2),
            nn.Flatten(),
            # Combine features from the full week before producing one score
            nn.Linear(64 * (window_hours // 8), 64),
            nn.LeakyReLU(0.2),
            nn.Linear(64, 1)
        )


    def forward(self, windows: Tensor) -> Tensor:
        '''
        Return one score per window shaped (batch, hours, variables).
        '''
        return self.score(windows.transpose(1, 2)).squeeze(-1)
    
    
def _gradient_penalty(critic: WeatherCritic, real: Tensor, fake: Tensor) -> Tensor:
    '''
    Penalize deviations from a unit input-gradient norm.
    '''
    # One weight per window keeps each interpolation on the line between two weeks
    alpha = torch.rand(real.size(0), 1, 1, device = real.device, dtype = real.dtype)
    interpolated = (alpha * real + (1 - alpha) * fake).requires_grad_(True)

    scores = critic(interpolated)
    gradients, = torch.autograd.grad(outputs = scores.sum(), inputs = interpolated, create_graph = True)

    gradient_norm = gradients.flatten(start_dim = 1).norm(dim = 1)
    return (gradient_norm - 1).square().mean()


def critic_step(generator: WeatherGenerator, critic: WeatherCritic, real: Tensor, *, optimizer: Optimizer, latent_dim: int, penalty_weight: float) -> tuple[Tensor, Tensor]:
    '''
    Update the critic and return its loss and unweighted penalty.
    '''
    # Generate fake windows
    noise = torch.randn(real.size(0), latent_dim, device = real.device)
    with torch.no_grad():
        fake = generator(noise)

    penalty = _gradient_penalty(critic, real, fake)
    loss = critic(fake).mean() - critic(real).mean() + penalty_weight * penalty

    optimizer.zero_grad(set_to_none = True)
    loss.backward()
    optimizer.step()

    return loss.detach(), penalty.detach()


def generator_step(generator: WeatherGenerator, critic: WeatherCritic, *, optimizer: Optimizer, noise: Tensor) -> Tensor:
    '''
    Update the generator using a fixed critic and return its loss.
    '''
    # Freeze the critic's weights while keeping gradients through its scores
    critic.requires_grad_(False)
    optimizer.zero_grad(set_to_none = True)

    loss = -critic(generator(noise)).mean()
    loss.backward()
    optimizer.step()

    critic.requires_grad_(True)
    return loss.detach()