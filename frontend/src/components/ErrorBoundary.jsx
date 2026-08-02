import React from 'react';

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="screen-message">
          <h1>화면을 불러오지 못했습니다</h1>
          <p>잠시 후 새로고침하거나 관리자에게 문의하세요.</p>
        </main>
      );
    }
    return this.props.children;
  }
}
