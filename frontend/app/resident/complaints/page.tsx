'use client';

import { useState, useEffect, useCallback } from 'react';
import { apiClient } from '@/lib/api-client';
import { useAuthStore } from '@/lib/store/auth-store';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import {
  Wrench,
  PlusCircle,
  Loader2,
  AlertCircle,
  CheckCircle,
  Clock,
  Star,
  Eye,
  User,
  Users,
  ShieldCheck,
  Home,
} from 'lucide-react';

interface Complaint {
  id: string;
  society_id?: string;
  created_by_user_id?: string;
  ticket_number: string;
  title: string;
  description: string;
  category: string;
  scope: string;
  priority: string;
  status: string;
  sla_deadline: string;
  is_overdue: boolean;
  resolution_notes?: string;
  resident_rating?: number;
  resident_feedback?: string;
  created_at: string;
  creator_name?: string;
  creator_email?: string;
  creator_phone?: string;
  unit_number?: string;
  building_name?: string;
  floor_number?: number;
}

function formatDateTime(dateStr?: string | null): string {
  if (!dateStr) return 'N/A';
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return dateStr;
  }
}

export default function ResidentComplaintsPage() {
  const user = useAuthStore((state) => state.user);
  const societyId = user?.active_society_id;

  const [allComplaints, setAllComplaints] = useState<Complaint[]>([]);
  const [myComplaints, setMyComplaints] = useState<Complaint[]>([]);
  const [activeTab, setActiveTab] = useState<'all' | 'my'>('all');
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [closeLoading, setCloseLoading] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [viewingTicket, setViewingTicket] = useState<Complaint | null>(null);

  // New Ticket Form State
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('plumbing');
  const [scope, setScope] = useState('personal_unit');
  const [priority, setPriority] = useState('p3_medium');

  // Rating Modal State
  const [ratingTicketId, setRatingTicketId] = useState<string | null>(null);
  const [rating, setRating] = useState(5);
  const [feedbackText, setFeedbackText] = useState('');

  const fetchComplaints = useCallback(async () => {
    if (!societyId) {
      setLoading(false);
      return;
    }

    try {
      const [allRes, myRes] = await Promise.allSettled([
        apiClient.get(`/societies/${societyId}/complaints`),
        apiClient.get(`/societies/${societyId}/complaints/my`),
      ]);

      let allList: Complaint[] = [];
      let myList: Complaint[] = [];

      if (allRes.status === 'fulfilled') {
        const raw = allRes.value.data?.data || allRes.value.data || [];
        allList = Array.isArray(raw) ? raw : [];
      }
      if (myRes.status === 'fulfilled') {
        const raw = myRes.value.data?.data || myRes.value.data || [];
        myList = Array.isArray(raw) ? raw : [];
      }

      setAllComplaints(allList);
      setMyComplaints(
        myList.length > 0
          ? myList
          : allList.filter((c) => c.created_by_user_id === user?.user_id)
      );
    } catch (err: unknown) {
      if (err instanceof Error) {
        setFeedback({ type: 'error', message: err.message });
      }
    } finally {
      setLoading(false);
    }
  }, [societyId, user?.user_id]);

  useEffect(() => {
    fetchComplaints();
  }, [fetchComplaints]);

  // Create Complaint
  const handleCreateComplaint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!societyId) return;

    setActionLoading(true);
    setFeedback(null);

    try {
      await apiClient.post(`/societies/${societyId}/complaints`, {
        title: title.trim(),
        description: description.trim(),
        category,
        scope,
        priority,
      });

      setFeedback({
        type: 'success',
        message: 'Maintenance ticket created! A technician has been notified.',
      });
      setTitle('');
      setDescription('');
      setShowForm(false);
      await fetchComplaints();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setFeedback({ type: 'error', message: err.message });
      } else {
        setFeedback({ type: 'error', message: 'Failed to create complaint ticket.' });
      }
    } finally {
      setActionLoading(false);
    }
  };

  // Close & Rate Ticket
  const handleCloseAndRate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!societyId || !ratingTicketId) return;

    setCloseLoading(ratingTicketId);
    setFeedback(null);

    try {
      await apiClient.post(`/societies/${societyId}/complaints/${ratingTicketId}/close`, {
        resident_rating: Number(rating),
        resident_feedback: feedbackText.trim() || undefined,
      });

      setFeedback({ type: 'success', message: 'Thank you! Your feedback has been recorded and ticket closed.' });
      setRatingTicketId(null);
      setFeedbackText('');
      await fetchComplaints();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setFeedback({ type: 'error', message: err.message });
      } else {
        setFeedback({ type: 'error', message: 'Failed to close ticket.' });
      }
    } finally {
      setCloseLoading(null);
    }
  };

  const getPriorityBadge = (p: string) => {
    switch (p.toLowerCase()) {
      case 'p1_critical':
      case 'p1':
        return <Badge variant="destructive" className="text-[10px]">P1 - 4h SLA</Badge>;
      case 'p2_high':
      case 'p2':
        return <Badge className="bg-amber-600 text-white text-[10px]">P2 - 24h SLA</Badge>;
      case 'p3_medium':
      case 'p3':
        return <Badge variant="outline" className="border-blue-400 text-blue-600 text-[10px]">P3 - 48h SLA</Badge>;
      default:
        return <Badge variant="secondary" className="text-[10px]">P4 - 72h SLA</Badge>;
    }
  };

  const getStatusBadge = (s: string) => {
    switch (s.toLowerCase()) {
      case 'resolved':
        return <Badge className="bg-emerald-600 text-white text-[10px]">RESOLVED</Badge>;
      case 'closed':
        return <Badge variant="secondary" className="text-[10px]">CLOSED</Badge>;
      case 'in_progress':
        return <Badge className="bg-blue-600 text-white text-[10px]">IN PROGRESS</Badge>;
      case 'open':
        return <Badge variant="outline" className="border-amber-500 text-amber-600 text-[10px]">OPEN</Badge>;
      default:
        return <Badge variant="secondary" className="text-[10px]">{s}</Badge>;
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-zinc-200 dark:border-zinc-800 pb-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50 flex items-center gap-2">
            <Wrench className="h-6 w-6 text-indigo-600" />
            <span>Helpdesk & Maintenance Complaints</span>
          </h1>
          <p className="text-sm text-zinc-500 mt-1">
            Report flat or common area maintenance issues with guaranteed SLA resolution tracking.
          </p>
        </div>

        <Button
          size="sm"
          onClick={() => setShowForm(!showForm)}
          className="bg-indigo-600 hover:bg-indigo-700 text-white h-8 text-xs font-semibold flex items-center gap-1.5"
        >
          <PlusCircle className="h-3.5 w-3.5" />
          <span>Raise Ticket</span>
        </Button>
      </div>

      {/* Feedback Banner */}
      {feedback && (
        <div
          className={`p-3.5 rounded-lg text-sm flex items-center gap-2 border ${
            feedback.type === 'success'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/50 dark:border-emerald-900 dark:text-emerald-300'
              : 'bg-red-50 border-red-200 text-red-800 dark:bg-red-950/50 dark:border-red-900 dark:text-red-300'
          }`}
        >
          {feedback.type === 'success' ? (
            <CheckCircle className="h-4 w-4 shrink-0 text-emerald-600" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          )}
          <span>{feedback.message}</span>
        </div>
      )}

      {/* Raise Ticket Modal Drawer */}
      {showForm && (
        <Card className="border border-indigo-200 dark:border-indigo-900 bg-white dark:bg-zinc-950">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-bold flex items-center gap-2">
              <PlusCircle className="h-5 w-5 text-indigo-600" />
              <span>Raise Maintenance Complaint</span>
            </CardTitle>
            <CardDescription className="text-xs">
              Describe the issue and our society maintenance crew will be dispatched as per SLA.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateComplaint} className="space-y-4">
              <div className="space-y-1">
                <Label htmlFor="ticketTitle" className="text-xs font-medium">
                  Issue Summary
                </Label>
                <Input
                  id="ticketTitle"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Water leakage in kitchen sink pipe"
                  required
                  className="h-9 text-sm"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="space-y-1">
                  <Label htmlFor="category" className="text-xs font-medium">
                    Category
                  </Label>
                  <select
                    id="category"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full h-9 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 px-3 text-sm"
                  >
                    <option value="plumbing">Plumbing</option>
                    <option value="electrical">Electrical</option>
                    <option value="carpentry">Carpentry</option>
                    <option value="elevator">Elevator / Lift</option>
                    <option value="housekeeping">Housekeeping / Cleaning</option>
                    <option value="security">Security</option>
                    <option value="other">Other Issue</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <Label htmlFor="scope" className="text-xs font-medium">
                    Location Scope
                  </Label>
                  <select
                    id="scope"
                    value={scope}
                    onChange={(e) => setScope(e.target.value)}
                    className="w-full h-9 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 px-3 text-sm"
                  >
                    <option value="personal_unit">Inside My Flat</option>
                    <option value="common_area">Common Area (Corridor/Lobby)</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <Label htmlFor="priority" className="text-xs font-medium">
                    Urgency (SLA)
                  </Label>
                  <select
                    id="priority"
                    value={priority}
                    onChange={(e) => setPriority(e.target.value)}
                    className="w-full h-9 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 px-3 text-sm"
                  >
                    <option value="p3_medium">P3 - Medium (48h)</option>
                    <option value="p2_high">P2 - High (24h)</option>
                    <option value="p1_critical">P1 - Critical (4h)</option>
                    <option value="p4_low">P4 - Low (72h)</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1">
                <Label htmlFor="desc" className="text-xs font-medium">
                  Detailed Description
                </Label>
                <textarea
                  id="desc"
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Provide any helpful instructions or specific timings when you are available."
                  required
                  className="w-full rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-3 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowForm(false)}
                  className="h-8 text-xs"
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={actionLoading}
                  className="bg-indigo-600 hover:bg-indigo-700 text-white h-8 text-xs font-semibold"
                >
                  {actionLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Submit Ticket'}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Rate & Close Modal Inline Form */}
      {ratingTicketId && (
        <Card className="border border-emerald-300 dark:border-emerald-900 bg-emerald-50/50 dark:bg-emerald-950/20">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold text-emerald-950 dark:text-emerald-200">
              Confirm Resolution & Feedback
            </CardTitle>
            <CardDescription className="text-xs">
              Rate the service received to close this maintenance ticket.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCloseAndRate} className="space-y-3">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Satisfaction:</span>
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    type="button"
                    onClick={() => setRating(star)}
                    className="p-1 focus:outline-none"
                  >
                    <Star
                      className={`h-5 w-5 ${
                        star <= rating ? 'text-amber-500 fill-amber-500' : 'text-zinc-300'
                      }`}
                    />
                  </button>
                ))}
              </div>

              <Input
                value={feedbackText}
                onChange={(e) => setFeedbackText(e.target.value)}
                placeholder="Optional feedback (e.g. Prompt service, technician was polite)"
                className="h-9 text-sm bg-white dark:bg-zinc-900"
              />

              <div className="flex justify-end gap-2 pt-1">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setRatingTicketId(null)}
                  className="h-8 text-xs"
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={closeLoading === ratingTicketId}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white h-8 text-xs font-semibold"
                >
                  {closeLoading === ratingTicketId ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    'Close Ticket'
                  )}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Scope Filter Tabs */}
      <div className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-800 pb-2">
        <button
          onClick={() => setActiveTab('all')}
          className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors flex items-center gap-1.5 ${
            activeTab === 'all'
              ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900'
              : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100'
          }`}
        >
          <Users className="h-3.5 w-3.5" />
          <span>All Community Complaints ({allComplaints.length})</span>
        </button>

        <button
          onClick={() => setActiveTab('my')}
          className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors flex items-center gap-1.5 ${
            activeTab === 'my'
              ? 'bg-indigo-600 text-white'
              : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100'
          }`}
        >
          <User className="h-3.5 w-3.5" />
          <span>My Tickets ({myComplaints.length})</span>
        </button>
      </div>

      {/* Complaints List */}
      <Card className="border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-950">
        <CardHeader className="py-4">
          <CardTitle className="text-base font-semibold">
            {activeTab === 'all' ? 'All Society Complaints' : 'My Maintenance Requests'}
          </CardTitle>
          <CardDescription>
            {activeTab === 'all'
              ? `Showing ${allComplaints.length} tickets across society. Community issues are visible for transparency.`
              : `${myComplaints.length} tickets registered under your profile.`}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex justify-center py-16">
              <Loader2 className="h-8 w-8 animate-spin text-zinc-400" />
            </div>
          ) : (activeTab === 'all' ? allComplaints : myComplaints).length === 0 ? (
            <div className="text-center py-16 border border-dashed rounded-xl border-zinc-200 dark:border-zinc-800 space-y-2">
              <CheckCircle className="h-10 w-10 text-emerald-500 mx-auto" />
              <p className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                {activeTab === 'all' ? 'No society tickets found' : 'No tickets reported by you'}
              </p>
              <p className="text-xs text-zinc-500 max-w-sm mx-auto">
                Need help with plumbing, electrical, elevator, or society repairs? Open a ticket anytime.
              </p>
              <Button
                size="sm"
                onClick={() => setShowForm(true)}
                className="bg-indigo-600 hover:bg-indigo-700 text-white mt-2 text-xs"
              >
                Raise Issue
              </Button>
            </div>
          ) : (
            <div className="divide-y divide-zinc-100 dark:divide-zinc-800">
              {(activeTab === 'all' ? allComplaints : myComplaints).map((ticket) => {
                const isMyTicket = ticket.created_by_user_id === user?.user_id;
                const isResolved = ticket.status.toLowerCase() === 'resolved';
                return (
                  <div key={ticket.id} className="py-4 space-y-2.5">
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold text-zinc-500">
                          {ticket.ticket_number}
                        </span>
                        <h2 className="font-bold text-sm text-zinc-900 dark:text-zinc-100">
                          {ticket.title}
                        </h2>
                        {getPriorityBadge(ticket.priority)}
                        {getStatusBadge(ticket.status)}
                        {isMyTicket ? (
                          <Badge className="bg-indigo-600 text-white text-[10px] font-semibold">
                            My Ticket
                          </Badge>
                        ) : (
                          <Badge variant="outline" className="border-zinc-300 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 text-[10px] bg-zinc-50 dark:bg-zinc-900">
                            Community Issue • Read-Only
                          </Badge>
                        )}
                      </div>

                      <div className="flex items-center gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setViewingTicket(ticket)}
                          className="h-7 text-xs flex items-center gap-1.5"
                        >
                          <Eye className="h-3 w-3" />
                          <span>View</span>
                        </Button>

                        {isMyTicket && isResolved && (
                          <Button
                            size="sm"
                            onClick={() => setRatingTicketId(ticket.id)}
                            className="bg-emerald-600 hover:bg-emerald-700 text-white h-7 text-xs flex items-center gap-1 font-semibold"
                          >
                            <Star className="h-3 w-3" />
                            <span>Verify & Close</span>
                          </Button>
                        )}

                        {!isMyTicket && (
                          <span className="text-[11px] text-zinc-400 italic font-medium px-2 py-0.5 rounded bg-zinc-50 dark:bg-zinc-900">
                            Read-Only
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Origin / Reporter Identification Box */}
                    <div className="flex items-center gap-2 text-xs text-zinc-600 dark:text-zinc-400 bg-zinc-50 dark:bg-zinc-900/60 p-2 rounded-lg border border-zinc-200 dark:border-zinc-800">
                      <Home className="h-3.5 w-3.5 text-zinc-400 shrink-0" />
                      <span className="font-medium text-zinc-800 dark:text-zinc-200">
                        {ticket.unit_number
                          ? `${ticket.building_name ? `${ticket.building_name} • ` : ''}Flat ${ticket.unit_number}`
                          : 'Common Area'}
                      </span>
                      <span>•</span>
                      <span>
                        {isMyTicket ? 'Reported by you' : `Reported by ${ticket.creator_name || 'Neighbor'}`}
                      </span>
                    </div>

                    <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                      {ticket.description}
                    </p>

                    {ticket.resolution_notes && (
                      <div className="p-2.5 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-900 dark:text-emerald-300">
                        <span className="font-semibold">Technician Resolution: </span>
                        {ticket.resolution_notes}
                      </div>
                    )}

                    {((ticket.resident_rating !== undefined && ticket.resident_rating !== null) || ticket.resident_feedback) && (
                      <div className="p-2.5 rounded-lg bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/60 text-xs space-y-0.5">
                        <div className="flex items-center gap-1 text-amber-800 dark:text-amber-300 font-semibold text-[11px]">
                          <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                          <span>Resolution Rating: {ticket.resident_rating} / 5 Stars</span>
                        </div>
                        {ticket.resident_feedback && (
                          <p className="text-zinc-600 dark:text-zinc-400 italic text-[11px] pl-4">
                            &quot;{ticket.resident_feedback}&quot;
                          </p>
                        )}
                      </div>
                    )}

                    <div className="flex items-center gap-3 text-[11px] text-zinc-400 pt-0.5 flex-wrap">
                      <span className="capitalize">{ticket.category}</span>
                      <span>• {ticket.scope.replace(/_/g, ' ')}</span>
                      <span className="flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        <span>SLA Deadline: {formatDateTime(ticket.sla_deadline)}</span>
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* View Complaint Ticket Dialog */}
      <Dialog open={!!viewingTicket} onOpenChange={(open) => !open && setViewingTicket(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <div className="flex items-center gap-2 mb-1 flex-wrap">
              <span className="font-mono text-xs font-bold text-zinc-500">
                {viewingTicket?.ticket_number}
              </span>
              {viewingTicket && getPriorityBadge(viewingTicket.priority)}
              {viewingTicket && getStatusBadge(viewingTicket.status)}
              {viewingTicket && (
                viewingTicket.created_by_user_id === user?.user_id ? (
                  <Badge className="bg-indigo-600 text-white text-[10px]">My Ticket</Badge>
                ) : (
                  <Badge variant="outline" className="border-zinc-300 text-zinc-500 text-[10px]">Community Ticket (Read-Only)</Badge>
                )
              )}
            </div>
            <DialogTitle className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
              {viewingTicket?.title}
            </DialogTitle>
            <DialogDescription className="flex items-center gap-2 text-xs text-zinc-400">
              <span>Opened on {viewingTicket && formatDateTime(viewingTicket.created_at)}</span>
            </DialogDescription>
          </DialogHeader>

          {viewingTicket && (
            <div className="space-y-4 py-2 text-sm">
              {/* Community Read-Only Warning if not author */}
              {viewingTicket.created_by_user_id !== user?.user_id && (
                <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold text-zinc-800 dark:text-zinc-200">
                    <ShieldCheck className="h-4 w-4 text-indigo-600" />
                    <span>Community Transparency Ticket</span>
                  </div>
                  <p className="leading-relaxed">
                    This maintenance ticket was reported by a fellow resident ({viewingTicket.unit_number ? `Flat ${viewingTicket.unit_number}` : (viewingTicket.creator_name || 'Neighbor')}).
                    You have read-only visibility into its progress and SLA status. Only the ticket reporter or society administration can add remarks or verify resolution.
                  </p>
                </div>
              )}

              <div className="p-3.5 rounded-xl bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 space-y-1">
                <span className="text-xs text-zinc-500 font-medium">Issue Description</span>
                <p className="text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed whitespace-pre-wrap">
                  {viewingTicket.description}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800">
                  <span className="text-xs text-zinc-500 block">Category</span>
                  <span className="font-semibold capitalize text-zinc-900 dark:text-zinc-100">{viewingTicket.category}</span>
                </div>
                <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800">
                  <span className="text-xs text-zinc-500 block">Scope</span>
                  <span className="font-semibold capitalize text-zinc-900 dark:text-zinc-100">{viewingTicket.scope.replace(/_/g, ' ')}</span>
                </div>
              </div>

              {viewingTicket.unit_number && (
                <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-900/30">
                  <span className="text-xs text-zinc-500 block">Registered Flat Unit</span>
                  <span className="font-semibold text-xs text-zinc-900 dark:text-zinc-100">
                    {viewingTicket.building_name ? `${viewingTicket.building_name} • ` : ''}Flat {viewingTicket.unit_number}
                    {viewingTicket.floor_number !== undefined && viewingTicket.floor_number !== null ? ` (Floor ${viewingTicket.floor_number})` : ''}
                  </span>
                </div>
              )}

              <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 flex items-center justify-between">
                <span className="text-xs text-zinc-500">SLA Resolution Target</span>
                <span className="text-xs font-medium text-zinc-900 dark:text-zinc-100">
                  {formatDateTime(viewingTicket.sla_deadline)}
                </span>
              </div>

              {viewingTicket.resolution_notes && (
                <div className="p-3.5 rounded-xl bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-900 space-y-1">
                  <span className="text-xs font-bold text-emerald-800 dark:text-emerald-300">Technician Resolution Notes</span>
                  <p className="text-xs text-emerald-950 dark:text-emerald-200">
                    {viewingTicket.resolution_notes}
                  </p>
                </div>
              )}

              {viewingTicket.resident_rating && (
                <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 flex items-center justify-between text-xs">
                  <span className="text-zinc-500">Resident Rating</span>
                  <span className="font-bold text-amber-500">★ {viewingTicket.resident_rating} / 5</span>
                </div>
              )}

              {viewingTicket.resident_feedback && (
                <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 text-xs">
                  <span className="text-zinc-500 block mb-1">Resident Remark</span>
                  <p className="italic text-zinc-700 dark:text-zinc-300">&quot;{viewingTicket.resident_feedback}&quot;</p>
                </div>
              )}

              <DialogFooter className="pt-2 flex sm:justify-between items-center">
                <Button variant="outline" size="sm" onClick={() => setViewingTicket(null)}>
                  Close
                </Button>
                {viewingTicket.created_by_user_id === user?.user_id && viewingTicket.status.toLowerCase() === 'resolved' && (
                  <Button
                    size="sm"
                    className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold flex items-center gap-1.5"
                    onClick={() => {
                      const id = viewingTicket.id;
                      setViewingTicket(null);
                      setRatingTicketId(id);
                    }}
                  >
                    <Star className="h-3.5 w-3.5" />
                    <span>Verify & Close</span>
                  </Button>
                )}
              </DialogFooter>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
