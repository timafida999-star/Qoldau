import { useEffect, useMemo, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { createListing, deleteListing, deleteListingImage, updateListing, uploadListingImages } from "@/api/listings";
import { API_BASE_URL } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { MapPicker } from "@/components/MapPicker";
import type { Category, Condition, Listing } from "@/types";
import { CATEGORY_VALUES, CONDITION_VALUES } from "@/utils/listingOptions";
import { apiErrorMessage } from "@/lib/apiError";
import { DEFAULT_MAP_CENTER } from "@/lib/mapDefaults";

type ListingFormValues = {
  title: string;
  description: string;
  category: Category;
  condition: Condition;
  address_text?: string;
};

// Keep in sync with settings.max_upload_bytes and ALLOWED_FORMATS in backend/app/utils/files.py
const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const ACCEPTED_PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];

interface ListingFormProps {
  initialListing?: Listing;
}

export function ListingForm({ initialListing }: ListingFormProps) {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const isEdit = Boolean(initialListing);

  const listingSchema = z.object({
    title: z.string().trim().min(3, t("form.shortTitle")).max(120),
    description: z.string().trim().min(10, t("form.shortDescription")).max(5000),
    category: z.enum(["electronics", "furniture", "clothes", "books", "kitchen", "kids", "other"]),
    condition: z.enum(["new", "like_new", "good", "fair", "worn"]),
    address_text: z.string().max(200).optional(),
  });

  const [position, setPosition] = useState<[number, number]>(
    initialListing ? [initialListing.latitude, initialListing.longitude] : DEFAULT_MAP_CENTER
  );
  const [files, setFiles] = useState<File[]>([]);
  const [existingImages, setExistingImages] = useState(initialListing?.images ?? []);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const previews = useMemo(() => files.map((file) => URL.createObjectURL(file)), [files]);
  useEffect(() => () => previews.forEach((url) => URL.revokeObjectURL(url)), [previews]);

  const photoCount = existingImages.length + files.length;
  const canRemoveExisting = existingImages.length > 1;

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ListingFormValues>({
    resolver: zodResolver(listingSchema),
    defaultValues: initialListing
      ? {
          title: initialListing.title,
          description: initialListing.description,
          category: initialListing.category,
          condition: initialListing.condition,
          address_text: initialListing.address_text ?? "",
        }
      : { category: "other", condition: "good" },
  });

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const selected = e.target.files ? Array.from(e.target.files) : [];
    e.target.value = "";

    const accepted: File[] = [];
    let problem: string | null = null;
    for (const file of selected) {
      if (!ACCEPTED_PHOTO_TYPES.includes(file.type)) {
        problem = t("form.photoWrongType", { name: file.name });
      } else if (file.size > MAX_PHOTO_BYTES) {
        problem = t("form.photoTooLarge", { name: file.name });
      } else {
        accepted.push(file);
      }
    }
    setPhotoError(problem);
    setFiles((prev) => [...prev, ...accepted]);
  }

  function removeSelectedFile(index: number) {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  }

  async function removeExistingImage(imageId: string) {
    if (!initialListing || !canRemoveExisting) return;
    setPhotoError(null);
    try {
      await deleteListingImage(initialListing.id, imageId);
      setExistingImages((prev) => prev.filter((img) => img.id !== imageId));
    } catch (err) {
      setPhotoError(apiErrorMessage(err, t("common.somethingWrong")));
    }
  }

  function submit(e: React.FormEvent<HTMLFormElement>) {
    if (photoCount === 0) {
      setPhotoError(t("form.photosRequired"));
    }
    void handleSubmit(onSubmit)(e);
  }

  async function onSubmit(values: ListingFormValues) {
    if (photoCount === 0) return;
    setError(null);
    const payload = {
      ...values,
      latitude: position[0],
      longitude: position[1],
    };

    try {
      if (isEdit && initialListing) {
        const listing = await updateListing(initialListing.id, payload);
        if (files.length > 0) {
          await uploadListingImages(listing.id, files);
        }
        navigate(`/listings/${listing.id}`);
        return;
      }

      const listing = await createListing(payload);
      try {
        await uploadListingImages(listing.id, files);
      } catch (uploadErr) {
        // A listing must not stay published without its photos: roll it back
        // so the next attempt does not leave a photo-less duplicate behind.
        await deleteListing(listing.id).catch(() => undefined);
        setError(apiErrorMessage(uploadErr, t("form.photoUploadFailed")));
        return;
      }
      navigate(`/listings/${listing.id}`);
    } catch (err) {
      setError(apiErrorMessage(err, t("common.somethingWrong")));
    }
  }

  return (
    <form onSubmit={submit} className="space-y-6" noValidate>
      <div className="space-y-2">
        <Label htmlFor="title">{t("form.title")}</Label>
        <Input id="title" placeholder={t("form.titlePlaceholder")} {...register("title")} />
        {errors.title && <p className="text-sm text-destructive">{errors.title.message}</p>}
      </div>

      <div className="space-y-2">
        <Label htmlFor="description">{t("form.description")}</Label>
        <Textarea
          id="description"
          placeholder={t("form.descriptionPlaceholder")}
          {...register("description")}
        />
        {errors.description && <p className="text-sm text-destructive">{errors.description.message}</p>}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="category">{t("form.category")}</Label>
          <Select id="category" {...register("category")}>
            {CATEGORY_VALUES.map((value) => (
              <option key={value} value={value}>
                {t(`category.${value}`)}
              </option>
            ))}
          </Select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="condition">{t("form.condition")}</Label>
          <Select id="condition" {...register("condition")}>
            {CONDITION_VALUES.map((value) => (
              <option key={value} value={value}>
                {t(`condition.${value}`)}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="address_text">{t("form.addressLabel")}</Label>
        <Input id="address_text" maxLength={200} placeholder={t("form.addressPlaceholder")} {...register("address_text")} />
      </div>

      <div className="space-y-2">
        <Label>{t("form.location")}</Label>
        <MapPicker
          latitude={position[0]}
          longitude={position[1]}
          onChange={(lat, lng) => setPosition([lat, lng])}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="images">{t("form.photos")}</Label>
        <Input
          id="images"
          type="file"
          accept={ACCEPTED_PHOTO_TYPES.join(",")}
          multiple
          onChange={handleFileChange}
          aria-describedby="images-hint"
          aria-invalid={Boolean(photoError)}
        />
        <p id="images-hint" className="text-xs text-muted-foreground">
          {t("form.photosHint")}
        </p>

        {existingImages.length > 0 && (
          <div className="flex flex-wrap gap-3 pt-2">
            {existingImages.map((img) => (
              <div key={img.id} className="relative h-20 w-20 overflow-hidden rounded-lg border border-border">
                <img src={`${API_BASE_URL}${img.image_url}`} alt="" className="h-full w-full object-contain" />
                {canRemoveExisting && (
                  <button
                    type="button"
                    onClick={() => removeExistingImage(img.id)}
                    aria-label={t("form.removePhoto")}
                    className="absolute right-1 top-1 rounded-full bg-background/90 p-0.5 shadow-sm"
                  >
                    <X className="h-3 w-3" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
        {isEdit && existingImages.length === 1 && (
          <p className="text-xs text-muted-foreground">{t("form.keepOnePhoto")}</p>
        )}

        {files.length > 0 && (
          <div className="flex flex-wrap gap-3 pt-2">
            {files.map((file, index) => (
              <div key={`${file.name}-${index}`} className="relative h-20 w-20 overflow-hidden rounded-lg border border-border">
                <img src={previews[index]} alt="" className="h-full w-full object-contain" />
                <button
                  type="button"
                  onClick={() => removeSelectedFile(index)}
                  aria-label={t("form.removePhoto")}
                  className="absolute right-1 top-1 rounded-full bg-background/90 p-0.5 shadow-sm"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}

        {photoError && (
          <p className="text-sm text-destructive" role="alert">
            {photoError}
          </p>
        )}
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Button type="submit" size="lg" disabled={isSubmitting}>
        {isSubmitting ? t("common.saving") : isEdit ? t("common.saveChanges") : t("form.publish")}
      </Button>
    </form>
  );
}
