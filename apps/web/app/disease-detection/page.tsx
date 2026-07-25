import { DiseaseChecker } from "@/components/disease/disease-checker";

export default async function DiseaseDetectionPage({
  searchParams,
}: {
  searchParams: Promise<{
    conversationId?: string;
    crop?: string;
    planId?: string;
  }>;
}) {
  const params = await searchParams;
  return (
    <div className="page">
      <DiseaseChecker
        conversationId={params.conversationId}
        crop={params.crop}
        planId={params.planId}
      />
    </div>
  );
}
