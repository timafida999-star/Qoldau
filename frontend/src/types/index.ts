export interface User {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  bio?: string | null;
  avatar_url?: string | null;
  rating_avg: number;
  rating_count: number;
  is_admin: boolean;
  email_verified: boolean;
  /** Server setting: publishing and reserving need a verified email. */
  email_verification_required: boolean;
  email_delivery_enabled: boolean;
  created_at: string;
}

export interface PublicUser {
  id: string;
  full_name: string;
  avatar_url?: string | null;
  bio?: string | null;
  rating_avg: number;
  rating_count: number;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface RegisterInput {
  email: string;
  password: string;
  full_name: string;
  phone?: string;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface UserUpdateInput {
  full_name?: string;
  phone?: string;
  bio?: string;
}

export type Category =
  | "electronics"
  | "furniture"
  | "clothes"
  | "books"
  | "kitchen"
  | "kids"
  | "other";

export type Condition = "new" | "like_new" | "good" | "fair" | "worn";

export type ListingStatus = "available" | "reserved" | "completed";

export interface ListingImage {
  id: string;
  image_url: string;
  /** Smaller copy for cards; null for images uploaded before thumbnails existed. */
  thumb_url?: string | null;
  position: number;
}

export interface Listing {
  id: string;
  owner_id: string;
  owner: PublicUser;
  title: string;
  description: string;
  category: Category;
  condition: Condition;
  status: ListingStatus;
  latitude: number;
  longitude: number;
  /** Coordinates are blurred until the viewer's reservation is accepted. */
  location_is_approximate: boolean;
  address_text?: string | null;
  images: ListingImage[];
  created_at: string;
  updated_at: string;
}

export interface ListingSummary {
  id: string;
  title: string;
  category: Category;
  condition: Condition;
  status: ListingStatus;
  latitude: number;
  longitude: number;
  location_is_approximate: boolean;
  /** Present only when the "near me" filter is active. */
  distance_km?: number | null;
  address_text?: string | null;
  images: ListingImage[];
  created_at: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export type ReservationStatus = "pending" | "accepted" | "declined" | "cancelled";

export interface ListingBrief {
  id: string;
  title: string;
  status: ListingStatus;
}

export interface Reservation {
  id: string;
  listing: ListingBrief;
  requester: PublicUser;
  status: ReservationStatus;
  /** Optional "why me?" note the requester attached to the request. */
  message?: string | null;
  chat_id: string | null;
  exchange_id: string | null;
  created_at: string;
  updated_at: string;
  role: "owner" | "requester";
}

export interface ChatMessage {
  id: string;
  chat_id: string;
  sender_id: string;
  content: string;
  created_at: string;
}

export interface ChatInfo {
  id: string;
  reservation_id: string;
  listing_title: string;
  other_participant: PublicUser;
  /** Present only while the reservation is accepted and the other side has a phone. */
  other_participant_phone?: string | null;
  created_at: string;
}

export interface ChatSummary {
  id: string;
  listing_id: string;
  listing_title: string;
  listing_image_url: string | null;
  other_participant: PublicUser;
  last_message: ChatMessage | null;
  unread_count: number;
  has_unread: boolean;
  created_at: string;
}

export type ExchangeStatus = "pending" | "completed";

export interface Exchange {
  id: string;
  reservation_id: string;
  status: ExchangeStatus;
  completed_at: string | null;
  created_at: string;
  listing_id: string;
  listing_title: string;
  owner_id: string;
  requester_id: string;
  role: "owner" | "requester";
  /** Confirmation code as text; present only when the viewer is the owner. */
  qr_code?: string | null;
  /** Present only while the reservation is accepted and the other side has a phone. */
  other_participant_phone?: string | null;
}

export interface Review {
  id: string;
  exchange_id: string;
  reviewer: PublicUser;
  reviewee_id: string;
  rating: number;
  comment: string | null;
  created_at: string;
}

export type NotificationType =
  | "reservation_requested"
  | "reservation_accepted"
  | "reservation_declined"
  | "reservation_cancelled"
  | "message_received"
  | "exchange_completed"
  | "review_received";

export interface AppNotification {
  id: string;
  type: NotificationType;
  actor_name?: string | null;
  entity_title?: string | null;
  link?: string | null;
  is_read: boolean;
  created_at: string;
}

export type ReportTargetType = "listing" | "user";
export type ReportReason = "spam" | "inappropriate" | "fraud" | "other";
export type ReportStatus = "open" | "resolved";

export interface Report {
  id: string;
  reporter: PublicUser;
  target_type: ReportTargetType;
  target_id: string;
  reason: ReportReason;
  description: string | null;
  status: ReportStatus;
  created_at: string;
}
