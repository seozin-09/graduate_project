import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import PublicArchive from './PublicArchive.jsx';

vi.mock('../api/client.js', () => ({
  api: {
    get: vi.fn((url) => {
      if (url === '/public/years/') return Promise.resolve({ data: [{ id: 1, year: new Date().getFullYear() }] });
      return Promise.resolve({
        data: [
          {
            id: 1,
            title: '자료 없는 작품',
            team_members: ['홍길동'],
            description: '첨부 자료가 없는 공개 작품입니다.',
            presentation_url: '',
            website_url: '',
            video_link: '',
          },
        ],
      });
    }),
  },
  errorMessage: () => '오류',
}));

describe('PublicArchive', () => {
  it('hides resource buttons when files and links are absent', async () => {
    render(<PublicArchive />);
    await waitFor(() => {
      expect(screen.getByText('자료 없는 작품')).toBeInTheDocument();
    });
    expect(screen.queryByText('PPT/PDF 보기')).not.toBeInTheDocument();
    expect(screen.queryByText('소개 사이트')).not.toBeInTheDocument();
    expect(screen.queryByText('시연 영상')).not.toBeInTheDocument();
  });
});
