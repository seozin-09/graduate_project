import { describe, expect, it } from 'vitest';
import { filterProjects, selectDefaultYear } from './archive.js';

describe('archive helpers', () => {
  it('selects the current year when it is public', () => {
    const years = [{ year: 2026 }, { year: 2025 }];
    expect(selectDefaultYear(years, 2026)).toEqual({ year: 2026 });
  });

  it('falls back to the latest public year when current year is absent', () => {
    const years = [{ year: 2025 }, { year: 2024 }];
    expect(selectDefaultYear(years, 2026)).toEqual({ year: 2025 });
  });

  it('filters projects by title or team member', () => {
    const projects = [
      { title: '자율주행 로봇', team_members: ['김하나'] },
      { title: '스마트 팩토리', team_members: ['이두리'] },
    ];
    expect(filterProjects(projects, '두리')).toHaveLength(1);
    expect(filterProjects(projects, '자율')).toHaveLength(1);
  });
});
