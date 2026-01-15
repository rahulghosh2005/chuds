# Contributing to Quant Research Platform

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## Code of Conduct

- Be respectful and inclusive
- Welcome newcomers and help them get started
- Focus on constructive feedback
- Be open to different viewpoints

## How to Contribute

### Reporting Bugs

1. Check if the bug has already been reported
2. Create a new issue using the bug report template
3. Provide clear steps to reproduce
4. Include relevant logs and screenshots

### Suggesting Features

1. Check if the feature has already been suggested
2. Create a new issue using the feature request template
3. Explain the problem it solves
4. Provide implementation suggestions if possible

### Pull Requests

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes following the code style
4. Write tests for your changes
5. Ensure all tests pass
6. Update documentation if needed
7. Commit with conventional commit format
8. Push to your fork (`git push origin feature/amazing-feature`)
9. Create a Pull Request

## Development Setup

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for detailed setup instructions.

## Code Style

### Python

- Follow PEP 8
- Use Black for formatting
- Use type hints where possible
- Keep functions focused and small
- Add docstrings for public functions

### TypeScript/JavaScript

- Follow ESLint rules
- Use Prettier for formatting
- Use TypeScript for type safety
- Keep components focused and reusable
- Add JSDoc comments where helpful

## Testing

- Write tests for new features
- Ensure all tests pass before submitting PR
- Aim for high test coverage
- Include integration tests for complex features

## Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Types

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Code style (formatting)
- `refactor`: Code refactoring
- `test`: Tests
- `chore`: Maintenance

## Pull Request Process

1. Update documentation for new features
2. Add tests for new functionality
3. Ensure all CI checks pass
4. Get at least one approval
5. Squash commits if requested
6. Merge to `develop` branch

## Questions?

Open an issue with the `question` label, or reach out to maintainers.

Thank you for contributing! 🎉
