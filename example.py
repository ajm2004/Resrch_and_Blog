"""Example script to demonstrate the AI Research & Blog Writing Crew."""

import asyncio
import logging
from pathlib import Path

# Setup basic logging
logging.basicConfig(level=logging.INFO)

from config.models import PipelineInput
from main import ResearchBlogPipeline

async def run_example():
    """Run a simple example of the pipeline."""
    print("🚀 AI Research & Blog Writing Crew - Example Run")
    print("=" * 50)
    
    # Create pipeline input
    pipeline_input = PipelineInput(
        topic="The Future of AI in Healthcare",
        tone="informative and optimistic",
        target_audience="healthcare professionals and technology enthusiasts",
        length_words=800,
        seo_keywords=["AI healthcare", "medical AI", "healthcare technology", "AI diagnosis"]
    )
    
    print(f"📝 Topic: {pipeline_input.topic}")
    print(f"👥 Audience: {pipeline_input.target_audience}")
    print(f"📏 Target length: {pipeline_input.length_words} words")
    print(f"🔍 SEO Keywords: {', '.join(pipeline_input.seo_keywords)}")
    print()
    
    # Initialize and run pipeline
    pipeline = ResearchBlogPipeline()
    
    try:
        result = await pipeline.run(pipeline_input)
        
        print("✅ Pipeline completed successfully!")
        print(f"📊 Final word count: {result.blog_post.word_count}")
        print(f"⭐ SEO score: {result.seo_report.seo_score:.1f}/100")
        print(f"📚 Sources used: {len(result.research_brief.sources)}")
        print(f"⏱️ Total time: {result.total_execution_time:.1f} seconds")
        print()
        print("📁 Generated files:")
        print(f"  • Research Brief: {result.research_brief_path}")
        print(f"  • Final Blog Post: {result.final_path}")
        print(f"  • SEO Report: {result.seo_report_path}")
        
        return result
        
    except Exception as e:
        print(f"❌ Pipeline failed: {str(e)}")
        logging.exception("Pipeline execution failed")
        return None

if __name__ == "__main__":
    # Check if .env file exists
    env_file = Path(".env")
    if not env_file.exists():
        print("⚠️ No .env file found!")
        print("Please create a .env file with your API keys.")
        print("See .env.example for the required format.")
        print()
        print("Minimum required:")
        print("GEMINI_API_KEY=your_api_key_here")
        exit(1)
    
    # Run the example
    asyncio.run(run_example())
