import React, { useCallback, useEffect, useState } from "react";
import "./App.css";

const API_BASE = "http://localhost:5000";

const PLATFORMS = [
  { key: "linkedin", label: "LinkedIn", color: "#0077b5", barColor: "#0077b5" },
  { key: "twitter", label: "Twitter", color: "#1da1f2", barColor: "#000000" },
  { key: "instagram", label: "Instagram", color: "#e1306c", barColor: "#e1306c" },
  { key: "facebook", label: "Facebook", color: "#1877f2", barColor: "#0d47a1" },
];

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.message || data.error || `Request failed (${response.status})`);
  }
  return data;
}

function formatDateTimeLocalValue(scheduledTime) {
  if (!scheduledTime) return "";
  const normalized = scheduledTime.replace(" ", "T");
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function toBackendSchedule(value) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:00`;
}

function PostCard({ post, onRefresh }) {
  const [activeTab, setActiveTab] = useState("linkedin");
  const [edits, setEdits] = useState({
    linkedin: post.linkedin || "",
    twitter: Array.isArray(post.twitter) ? post.twitter.join("\n\n") : "",
    instagram: post.instagram || "",
    facebook: post.facebook || "",
  });
  const [scheduleInput, setScheduleInput] = useState(
    formatDateTimeLocalValue(post.scheduled_time)
  );
  const [saving, setSaving] = useState(false);
  const [scheduling, setScheduling] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [publishResults, setPublishResults] = useState(null);
  const [actionError, setActionError] = useState("");

  useEffect(() => {
    setEdits({
      linkedin: post.linkedin || "",
      twitter: Array.isArray(post.twitter) ? post.twitter.join("\n\n") : "",
      instagram: post.instagram || "",
      facebook: post.facebook || "",
    });
    setScheduleInput(formatDateTimeLocalValue(post.scheduled_time));
    setPublishResults(null);
  }, [post]);

  const handleSave = async () => {
    try {
      setSaving(true);
      setActionError("");
      const twitterArray = edits.twitter
        .split(/\n\n+/)
        .map((t) => t.trim())
        .filter(Boolean);
      await apiRequest(`/posts/${post.id}`, {
        method: "PUT",
        body: JSON.stringify({
          linkedin: edits.linkedin,
          twitter: twitterArray,
          instagram: edits.instagram,
          facebook: edits.facebook,
        }),
      });
      onRefresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleSchedule = async () => {
    if (!scheduleInput) {
      setActionError("Pick a date and time to schedule.");
      return;
    }
    try {
      setScheduling(true);
      setActionError("");
      const scheduled_time = toBackendSchedule(scheduleInput);
      await apiRequest(`/posts/${post.id}`, {
        method: "PUT",
        body: JSON.stringify({ scheduled_time }),
      });
      onRefresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setScheduling(false);
    }
  };

  const handlePublish = async () => {
    try {
      setPublishing(true);
      setActionError("");
      setPublishResults(null);
      const data = await apiRequest(`/posts/${post.id}/publish`, {
        method: "POST",
        body: JSON.stringify({
          platforms: ["linkedin", "twitter", "instagram", "facebook"],
        }),
      });
      setPublishResults(data.results);
      onRefresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setPublishing(false);
    }
  };

  const handleStatus = async (status) => {
    try {
      setActionError("");
      await apiRequest(`/posts/${post.id}/${status}`, { method: "PUT" });
      onRefresh();
    } catch (err) {
      setActionError(err.message);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm("Delete this post permanently?")) return;
    try {
      setActionError("");
      await apiRequest(`/posts/${post.id}`, { method: "DELETE" });
      onRefresh();
    } catch (err) {
      setActionError(err.message);
    }
  };

  const activePlatform = PLATFORMS.find((p) => p.key === activeTab);
  const isDemoMode =
    publishResults &&
    Object.values(publishResults).some((result) => result && result.demo);

  return (
    <article className="post-card">
      <header className="post-card-header">
        <div>
          <h3>{post.file_name || "Untitled"}</h3>
          <p className="post-meta">
            Created: {post.created_at ? new Date(post.created_at).toLocaleString() : "—"}
            {post.scheduled_time && (
              <span className="scheduled"> · Scheduled: {post.scheduled_time}</span>
            )}
          </p>
        </div>
        <span className={`status-badge status-${post.status}`}>{post.status}</span>
      </header>

      <div className="schedule-row">
        <label htmlFor={`schedule-${post.id}`}>Schedule post</label>
        <div className="schedule-controls">
          <input
            id={`schedule-${post.id}`}
            type="datetime-local"
            className="schedule-input"
            value={scheduleInput}
            onChange={(e) => setScheduleInput(e.target.value)}
          />
          <button
            type="button"
            className="btn btn-schedule"
            onClick={handleSchedule}
            disabled={scheduling}
          >
            {scheduling ? "Saving…" : "Schedule Post"}
          </button>
        </div>
      </div>

      <div className="tab-bar">
        {PLATFORMS.map((platform) => (
          <button
            key={platform.key}
            type="button"
            className={`tab-btn ${activeTab === platform.key ? "active" : ""}`}
            style={{
              "--platform-color": platform.color,
              borderColor: activeTab === platform.key ? platform.color : "transparent",
            }}
            onClick={() => setActiveTab(platform.key)}
          >
            {platform.label}
          </button>
        ))}
      </div>

      <textarea
        className="edit-area"
        style={{ borderColor: activePlatform?.color }}
        value={edits[activeTab]}
        onChange={(e) => setEdits({ ...edits, [activeTab]: e.target.value })}
        rows={activeTab === "twitter" ? 10 : 8}
      />

      {actionError && <p className="card-error">{actionError}</p>}

      <div className="card-actions">
        <button
          type="button"
          className="btn btn-publish"
          onClick={handlePublish}
          disabled={publishing}
        >
          {publishing ? "Publishing…" : "Publish All Platforms"}
        </button>
        <button type="button" className="btn btn-approve" onClick={() => handleStatus("approve")}>
          Approve
        </button>
        <button type="button" className="btn btn-reject" onClick={() => handleStatus("reject")}>
          Reject
        </button>
        <button type="button" className="btn btn-save" onClick={handleSave} disabled={saving}>
          {saving ? "Saving…" : "Save Edits"}
        </button>
        <button type="button" className="btn btn-delete" onClick={handleDelete}>
          Delete
        </button>
      </div>

      {isDemoMode && <span className="demo-badge">Demo Mode</span>}

      {publishResults && (
        <div className="publish-results">
          <h4>Publish Results</h4>
          {PLATFORMS.map((platform) => {
            const result = publishResults[platform.key];
            if (!result) return null;
            return (
              <div key={platform.key} className="publish-result-row">
                <span style={{ color: platform.color }}>{platform.label}</span>
                <span className={result.success ? "result-ok" : "result-fail"}>
                  {result.success ? "✓" : "✗"}
                </span>
                {result.demo && <span className="demo-tag">demo</span>}
                {result.error && <span className="result-error">{result.error}</span>}
              </div>
            );
          })}
        </div>
      )}
    </article>
  );
}

function AnalyticsSection({ analytics, loading, error, onRefresh }) {
  if (loading) {
    return (
      <div className="spinner-wrap">
        <div className="spinner" />
        <span>Loading analytics…</span>
      </div>
    );
  }

  if (error) {
    return <p className="error-banner">{error}</p>;
  }

  if (!analytics) return null;

  const breakdown = analytics.platform_breakdown || {};
  const maxPublished = Math.max(
    1,
    ...PLATFORMS.map((p) => breakdown[p.key]?.published || 0)
  );

  return (
    <div>
      <div className="stats-grid">
        <div className="stat-card">
          <span className="stat-value">{analytics.total_posts || 0}</span>
          <span className="stat-label">Total Posts</span>
        </div>
        <div className="stat-card">
          <span className="stat-value">{analytics.published_posts || 0}</span>
          <span className="stat-label">Published</span>
        </div>
        <div className="stat-card">
          <span className="stat-value">{analytics.pending_posts || 0}</span>
          <span className="stat-label">Pending</span>
        </div>
        <div className="stat-card">
          <span className="stat-value">{analytics.approved_posts || 0}</span>
          <span className="stat-label">Approved</span>
        </div>
      </div>

      <h3 className="chart-title">Platform Breakdown</h3>
      <div className="bar-chart">
        {PLATFORMS.map((platform) => {
          const data = breakdown[platform.key] || { published: 0, total_content: 0 };
          const width = `${Math.round((data.published / maxPublished) * 100)}%`;
          return (
            <div key={platform.key} className="bar-row">
              <span className="bar-label" style={{ color: platform.color }}>
                {platform.label}
              </span>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{ width, backgroundColor: platform.barColor }}
                />
              </div>
              <span className="bar-count">
                {data.published} / {data.total_content}
              </span>
            </div>
          );
        })}
      </div>

      <button type="button" className="btn btn-ghost analytics-refresh" onClick={onRefresh}>
        Refresh Analytics
      </button>
    </div>
  );
}

function App() {
  const [fileId, setFileId] = useState("");
  const [instruction, setInstruction] = useState("");
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState("");
  const [lastResult, setLastResult] = useState(null);

  const [posts, setPosts] = useState([]);
  const [loadingPosts, setLoadingPosts] = useState(true);
  const [postsError, setPostsError] = useState("");

  const [analytics, setAnalytics] = useState(null);
  const [loadingAnalytics, setLoadingAnalytics] = useState(true);
  const [analyticsError, setAnalyticsError] = useState("");

  const loadPosts = useCallback(async () => {
    try {
      setLoadingPosts(true);
      setPostsError("");
      const data = await apiRequest("/posts");
      setPosts(data.posts || []);
    } catch (err) {
      setPostsError(err.message);
    } finally {
      setLoadingPosts(false);
    }
  }, []);

  const loadAnalytics = useCallback(async () => {
    try {
      setLoadingAnalytics(true);
      setAnalyticsError("");
      const data = await apiRequest("/analytics");
      setAnalytics(data);
    } catch (err) {
      setAnalyticsError(err.message);
    } finally {
      setLoadingAnalytics(false);
    }
  }, []);

  useEffect(() => {
    loadPosts();
    loadAnalytics();
  }, [loadPosts, loadAnalytics]);

  const handleRefreshAll = async () => {
    await Promise.all([loadPosts(), loadAnalytics()]);
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!fileId.trim()) {
      setGenerateError("Google Drive File ID is required.");
      return;
    }
    try {
      setGenerating(true);
      setGenerateError("");
      setLastResult(null);
      const data = await apiRequest("/generate", {
        method: "POST",
        body: JSON.stringify({
          file_id: fileId.trim(),
          instruction: instruction.trim() || "Create engaging social media posts",
        }),
      });
      setLastResult(data);
      await handleRefreshAll();
    } catch (err) {
      setGenerateError(err.message);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="app">
      <header className="app-header">
        <h1>Social Media Agent</h1>
        <p>Generate, review, schedule, publish, and track multi-platform content</p>
      </header>

      <section className="section generate-section">
        <h2>Generate Content</h2>
        <form onSubmit={handleGenerate}>
          <label htmlFor="fileId">Google Drive File ID</label>
          <input
            id="fileId"
            type="text"
            value={fileId}
            onChange={(e) => setFileId(e.target.value)}
            placeholder="Paste your Google Drive file ID"
          />

          <label htmlFor="instruction">Instruction</label>
          <textarea
            id="instruction"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            placeholder="create a professional LinkedIn post and Twitter thread, schedule Monday 9am"
            rows={5}
          />

          <button type="submit" className="btn btn-primary" disabled={generating}>
            {generating ? "Generating…" : "Generate"}
          </button>

          {generating && (
            <div className="spinner-wrap">
              <div className="spinner" />
              <span>Reading Drive file and generating content…</span>
            </div>
          )}

          {generateError && <p className="error-banner">{generateError}</p>}

          {lastResult && (
            <div className="result-banner">
              <strong>Generated post #{lastResult.post_id}</strong>
              {lastResult.scheduled_time && (
                <span> · Scheduled for {lastResult.scheduled_time}</span>
              )}
            </div>
          )}
        </form>
      </section>

      <section className="section review-section">
        <div className="section-title-row">
          <h2>Review Dashboard</h2>
          <button type="button" className="btn btn-ghost" onClick={handleRefreshAll}>
            Refresh
          </button>
        </div>

        {loadingPosts && (
          <div className="spinner-wrap">
            <div className="spinner" />
            <span>Loading posts…</span>
          </div>
        )}

        {postsError && <p className="error-banner">{postsError}</p>}

        {!loadingPosts && !postsError && posts.length === 0 && (
          <p className="empty-state">No posts yet. Generate your first batch above.</p>
        )}

        <div className="posts-grid">
          {posts.map((post) => (
            <PostCard key={post.id} post={post} onRefresh={handleRefreshAll} />
          ))}
        </div>
      </section>

      <section className="section analytics-section">
        <div className="section-title-row">
          <h2>Analytics</h2>
        </div>
        <AnalyticsSection
          analytics={analytics}
          loading={loadingAnalytics}
          error={analyticsError}
          onRefresh={loadAnalytics}
        />
      </section>
    </div>
  );
}

export default App;
