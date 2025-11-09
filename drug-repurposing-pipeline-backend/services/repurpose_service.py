import json
import logging
import statistics
from openai import OpenAI
from db.neo4j_client import Neo4jClient
from analyzers.gene_analyzer import GeneAnalyzer
from analyzers.phenotype_analyzer import PhenotypeAnalyzer
from analyzers.disease_similarity_analyzer import DiseaseSimilarityAnalyzer
from analyzers.disease_hierarchy_analyzer import DiseaseHierarchyAnalyzer
from analyzers.phenotype_gene_analyzer import PhenotypeGeneAnalyzer
from analyzers.molecular_function_analyzer import MolecularFunctionAnalyzer
from analyzers.biological_process_analyzer import BiologicalProcessAnalyzer
from analyzers.combined_analyzer import CombinedAnalyzer
from services.txgnn_service import create_txgnn_score_map, integrate_txgnn_scores
from services.opentargets_service import OpenTargetsEntityEnhancer
from services.embedding_service import EmbeddingService
from services.scoring_service import integrate_gpt_scores, calculate_hybrid_score
# Import the new qualitative analysis module
from services.qualitative_analysis import (
    DISEASE_KNOWLEDGE_BASES,
    calculate_gene_quality_score,
    calculate_bp_quality_score,
    calculate_mf_quality_score,
    get_or_create_knowledge_base
)
# Import the new knowledge base service
from services.kb_service import get_kb_service
from config import Config

logger = logging.getLogger(__name__)

# Constants
SEED = 42  # Constant seed for reproducibility

class DrugRepurposingService:
    def __init__(self, txgnn_service):
        self.txgnn_service = txgnn_service

        # Use K2 Think for LLM/chat
        self.openai_client = OpenAI(
            api_key=Config.K2_THINK_API_KEY,
            base_url=Config.K2_THINK_BASE_URL
        )
        
        # Use Azure OpenAI for embeddings
        self.embedding_service = EmbeddingService(
            api_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_EMBEDDINGS_API_VERSION,
            embedding_deployment=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME
        )
    
    def verify_disease_exists(self, disease_name):
        """
        Verify if a disease exists in the knowledge graph
        
        Args:
            disease_name (str): Disease to verify
            
        Returns:
            tuple: (exists, suggestions) - Boolean indicating if disease exists and list of suggestions if not
        """
        neo4j_client = Neo4jClient()
        try:
            # Check if disease exists in graph - UPDATED to use 'disease' (lowercase) label
            disease_query = """
            MATCH (d:disease)
            WHERE d.name = $disease_name
            RETURN count(d) > 0 as exists
            """
            
            disease_exists = neo4j_client.execute_query(
                disease_query, 
                {'disease_name': disease_name}
            )[0]['exists']
            
            if not disease_exists:
                logger.warning(f"Disease '{disease_name}' not found in knowledge graph")
                ot_enhancer = OpenTargetsEntityEnhancer()
                similar_disease_results = ot_enhancer.find_similar_diseases(
                    disease_name=disease_name,
                    max_results=25
                )
                
                if similar_disease_results:
                    disease_names = [d['name'] for d in similar_disease_results]
                    # UPDATED to use 'disease' (lowercase) label
                    existing_diseases_query = """
                    MATCH (d:disease)
                    WHERE d.name IN $disease_names
                    RETURN d.name as name
                    """
                    existing_diseases = neo4j_client.execute_query(
                        existing_diseases_query,
                        {'disease_names': disease_names}
                    )
                    existing_disease_names = [d['name'] for d in existing_diseases]
                    return False, existing_disease_names
                
                return False, []
            
            return True, []
        
        finally:
            if neo4j_client:
                neo4j_client.close()
    
    def get_gpt_recommendations(self, disease_name, top_candidates, related_genes, related_phenotypes, 
                                related_diseases, model='gpt-4o'):
        """
        Get GPT-4 scores for drug candidates based on suitability
        
        Args:
            disease_name: Name of the disease
            top_candidates: List of drug candidates to score
            related_genes: Genes associated with the disease
            related_phenotypes: Phenotypes associated with the disease
            related_diseases: Similar diseases
            model: GPT model to use
            
        Returns:
            Dictionary with drug scores and explanations
        """
        try:
            drug_names = [drug['drug'] for drug in top_candidates]
            
            # Handle gene, phenotype, and disease data safely
            genes_list = related_genes if isinstance(related_genes, list) else list(related_genes) if related_genes else []
            phenotypes_list = related_phenotypes if isinstance(related_phenotypes, list) else list(related_phenotypes) if related_phenotypes else []
            diseases_list = related_diseases if isinstance(related_diseases, list) else list(related_diseases) if related_diseases else []
            
            # Create a detailed prompt for GPT-4
            prompt = f"""
            Task: Analyze and score the suitability of the following drug candidates for treating {disease_name}. 
            For each drug, provide a score between 0 and 1 (where 1 is highly suitable) based on current medical literature and knowledge.

            Disease: {disease_name}
            
            Related biological factors:
            - Associated genes: {', '.join(genes_list[:10]) if genes_list else 'None identified'}
            - Associated phenotypes: {', '.join(phenotypes_list[:10]) if phenotypes_list else 'None identified'}
            - Similar diseases: {', '.join(diseases_list[:10]) if diseases_list else 'None identified'}
            
            Drug candidates to score:
            {', '.join(drug_names[:100])}
            
            For each drug, please provide:
            1. The drug name
            2. A score (0 to 1) indicating suitability for {disease_name}
            3. A brief explanation of the score
            
            Format your response as a JSON object with the following structure:
            {{
                "scores": [
                    {{
                        "drug": "Drug name",
                        "score": 0.85,
                        "explanation": "Explanation of score"
                    }},
                    ...
                ]
            }}
            
            Ensure all provided drugs are scored based on their potential efficacy, safety, and relevance to the disease.
            """
            
            formatted_prompt = prompt + """
            IMPORTANT: Format your response ONLY as a valid JSON object without additional text, explanations, or markdown.
            """
            
            response = self.openai_client.chat.completions.create(
                model=Config.LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are a pharmaceutical expert specializing in drug repurposing. Provide evidence-based scores for drug candidates. Return response in valid JSON format only."},
                    {"role": "user", "content": formatted_prompt}
                ],
                seed=SEED,  # Add seed for reproducibility
                temperature=0  # Set temperature to 0 for deterministic output
            )
            
            try:
                content = response.choices[0].message.content
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                    
                scores_data = json.loads(content)
                logger.info(f"Retrieved {len(scores_data.get('scores', []))} scores from GPT-4")
                return scores_data
            
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse GPT response as JSON: {str(e)}")
                logger.debug(f"Raw GPT response: {response.choices[0].message.content}")
                return {
                    "scores": [],
                    "error": "Failed to parse response as JSON",
                    "raw_response": response.choices[0].message.content
                }
            
        except Exception as e:
            logger.error(f"Error getting GPT-4 scores: {str(e)}", exc_info=True)
            return {"scores": [], "error": str(e)}
    
    def apply_qualitative_analysis(self, disease_name, top_candidates, max_candidates=30):
        """
        Apply qualitative analysis to top drug candidates
        
        Args:
            disease_name: Name of the disease
            top_candidates: List of top drug candidates
            max_candidates: Maximum number of candidates to analyze
            
        Returns:
            Updated list of drug candidates with hybrid scores
        """
        disease_name_lower = disease_name.lower()
        
        # Get or create a knowledge base for the disease
        disease_knowledge = get_or_create_knowledge_base(disease_name)
        
        if not disease_knowledge:
            logger.info(f"No knowledge base available for {disease_name}. Skipping qualitative analysis.")
            return top_candidates
        
        logger.info(f"Applying qualitative analysis for {disease_name}")
        
        # Make sure we analyze all candidates that are passed in, up to max_candidates
        candidates_to_analyze = top_candidates[:min(len(top_candidates), max_candidates)]
        updated_candidates = []
        
        for candidate in candidates_to_analyze:
            drug_name = candidate['drug']
            
            # Get drug-specific data
            drug_genes = candidate.get('related_genes', [])
            drug_processes = candidate.get('related_biological_processes', [])
            drug_functions = candidate.get('related_molecular_functions', [])
            
            # Calculate qualitative scores
            gene_score, matched_genes = calculate_gene_quality_score(disease_knowledge, drug_genes)
            bp_score, matched_processes = calculate_bp_quality_score(disease_knowledge, drug_processes)
            mf_score, matched_functions = calculate_mf_quality_score(disease_knowledge, drug_functions)
            
            # Get quantitative score
            quantitative_score = candidate.get('combined_score', 0)
            
            # Calculate hybrid score
            hybrid_score = calculate_hybrid_score(
                quantitative_score=quantitative_score,
                gene_score=gene_score,
                bp_score=bp_score,
                mf_score=mf_score
            )
            
            # Only add qualitative analysis if there are actual matches
            has_qualitative_matches = (
                len(matched_genes) > 0 or 
                len(matched_processes) > 0 or 
                len(matched_functions) > 0
            )
            
            # Create updated candidate with qualitative scores
            updated_candidate = candidate.copy()
            updated_candidate['original_score'] = quantitative_score  # Keep the original score
            updated_candidate['combined_score'] = hybrid_score
            
            # Calculate impact (as a percentage)
            score_diff = hybrid_score - quantitative_score
            score_impact = (score_diff / max(1.0, quantitative_score)) * 100  # Avoid division by very small values
            
            # Only add qualitative_analysis field if there are actual matches
            if has_qualitative_matches:
                updated_candidate['qualitative_analysis'] = {
                    'gene_quality_score': gene_score,
                    'biological_process_quality_score': bp_score,
                    'molecular_function_quality_score': mf_score,
                    'matched_genes': matched_genes,
                    'matched_processes': matched_processes,
                    'matched_functions': matched_functions,
                    'score_impact_percentage': score_impact,
                    'weights_used': {
                        "quantitative": 0.5,
                        "gene": 0.25,
                        "biological_process": 0.15,
                        "molecular_function": 0.10
                    }
                }
            
            updated_candidates.append(updated_candidate)
        
        # Sort by new hybrid score
        updated_candidates.sort(key=lambda x: x['combined_score'], reverse=True)
        
        # Add remaining candidates from original list that weren't analyzed
        if len(top_candidates) > len(candidates_to_analyze):
            remaining_candidates = top_candidates[len(candidates_to_analyze):]
            updated_candidates.extend(remaining_candidates)
        
        return updated_candidates
    
    def find_similar_diseases_by_vector(self, query, top_k=10):
        """
        Find similar diseases in the vector database based on embedding similarity
        
        Args:
            query: User's disease query
            top_k: Number of results to return
            
        Returns:
            List of matching disease names
        """
        from pinecone import Pinecone
        pc = Pinecone(api_key=Config.PINECONE_API_KEY)
        
        try:
            # Create embedding for the query
            query_embedding = self.embedding_service.create_embeddings([query])[0]
            
            # Search the Pinecone index
            disease_index = pc.Index("disease-search")  # Your disease index name
            
            search_response = disease_index.query(
                vector=query_embedding,
                top_k=top_k,
                include_metadata=True
            )
            
            # Extract matching disease names from metadata
            # UPDATED to use proper metadata field names based on your vector database schema
            matches = []
            for match in search_response.matches:
                # Check if the expected metadata field exists (adjust field names as needed)
                disease_name = match.metadata.get('node_name', '') or match.metadata.get('name', '')
                if disease_name:
                    matches.append({
                        'name': disease_name,
                        'score': match.score,
                        'type': match.metadata.get('node_type', '') or match.metadata.get('type', ''),
                        'source': match.metadata.get('node_source', '') or match.metadata.get('source', '')
                    })
            
            return matches
        
        except Exception as e:
            logger.error(f"Error finding similar diseases by vector: {str(e)}", exc_info=True)
            return []
    
    def populate_drug_related_entities(self, drug_candidates):
        """
        Populate related entities (genes, biological processes, molecular functions) for drug candidates
        
        Args:
            drug_candidates: List of drug candidates to enrich with entity data
            
        Returns:
            List of drug candidates with entity data added
        """
        logger.info(f"Populating related entities for {len(drug_candidates)} drug candidates")
        
        # Create Neo4j client for querying
        neo4j_client = Neo4jClient()
        
        try:
            # Get all drug names
            drug_names = [candidate['drug'] for candidate in drug_candidates]
            
            # Query for drug genes - already has the correct relationship types
            logger.info("Querying for targeted genes...")
            gene_query = """
            MATCH (d:drug)-[r:drug_protein]->(g:gene_protein)
            WHERE d.name IN $drug_names AND r.display_relation = 'target'
            RETURN d.name AS drug, COLLECT(DISTINCT CASE WHEN g IS NOT NULL THEN g.name END) AS genes
            """
            gene_results = neo4j_client.execute_query(gene_query, {'drug_names': drug_names})
            gene_lookup = {result['drug']: [g for g in result['genes'] if g is not None] for result in gene_results}
            
            # Log gene results stats
            drugs_with_genes = len([d for d, genes in gene_lookup.items() if genes])
            total_genes = sum(len(genes) for genes in gene_lookup.values())
            logger.info(f"Found target genes for {drugs_with_genes}/{len(drug_names)} drugs, {total_genes} total genes")
            
            # Query for drug biological processes - with correct relationship types and properties
            logger.info("Querying for biological processes...")
            bp_query = """
            MATCH (d:drug)
            WHERE d.name IN $drug_names
            
            // Match drug to protein with target relation
            OPTIONAL MATCH (d)-[r1:drug_protein]->(g:gene_protein)
            WHERE r1.display_relation = 'target'
            
            // Match protein to biological process with interacts with relation
            OPTIONAL MATCH (g)-[r2:bioprocess_protein]->(bp:biological_process)
            WHERE r2.display_relation = 'interacts with'
            
            WITH d, COLLECT(DISTINCT CASE WHEN bp IS NOT NULL THEN bp.name END) AS processes
            RETURN d.name AS drug, processes
            """
            bp_results = neo4j_client.execute_query(bp_query, {'drug_names': drug_names})
            bp_lookup = {result['drug']: [bp for bp in result['processes'] if bp is not None] for result in bp_results}
            
            # Log BP results stats
            drugs_with_bps = len([d for d, bps in bp_lookup.items() if bps])
            total_bps = sum(len(bps) for bps in bp_lookup.values())
            logger.info(f"Found biological processes for {drugs_with_bps}/{len(drug_names)} drugs, {total_bps} total processes")
            
            # Query for drug molecular functions - using correct relationship types and properties from PrimeKG
            logger.info("Querying for molecular functions...")
            mf_query = """
            MATCH (d:drug)
            WHERE d.name IN $drug_names
            
            // Match drug to protein with target relation
            OPTIONAL MATCH (d)-[r1:drug_protein]->(g:gene_protein)
            WHERE r1.display_relation = 'target'
            
            // Match protein to molecular function with interacts with relation
            OPTIONAL MATCH (g)-[r2:molfunc_protein]->(mf:molecular_function)
            WHERE r2.display_relation = 'interacts with'
            
            WITH d, COLLECT(DISTINCT CASE WHEN mf IS NOT NULL THEN mf.name END) AS functions
            RETURN d.name AS drug, functions
            """
            mf_results = neo4j_client.execute_query(mf_query, {'drug_names': drug_names})
            mf_lookup = {result['drug']: [mf for mf in result['functions'] if mf is not None] for result in mf_results}
            
            # Log MF results stats
            drugs_with_mfs = len([d for d, mfs in mf_lookup.items() if mfs])
            total_mfs = sum(len(mfs) for mfs in mf_lookup.values())
            logger.info(f"Found molecular functions for {drugs_with_mfs}/{len(drug_names)} drugs, {total_mfs} total functions")
            
            # Query for drug cellular components (CC) from PrimeKG
            logger.info("Querying for cellular components...")
            cc_query = """
            MATCH (d:drug)
            WHERE d.name IN $drug_names
            
            // Match drug to protein with target relation
            OPTIONAL MATCH (d)-[r1:drug_protein]->(g:gene_protein)
            WHERE r1.display_relation = 'target'
            
            // Match protein to cellular component with interacts with relation
            OPTIONAL MATCH (g)-[r2:cellcomp_protein]->(cc:cellular_component)
            WHERE r2.display_relation = 'interacts with'
            
            WITH d, COLLECT(DISTINCT CASE WHEN cc IS NOT NULL THEN cc.name END) AS components
            RETURN d.name AS drug, components
            """
            cc_results = neo4j_client.execute_query(cc_query, {'drug_names': drug_names})
            cc_lookup = {result['drug']: [cc for cc in result['components'] if cc is not None] for result in cc_results}
            
            # Log CC results stats
            drugs_with_ccs = len([d for d, ccs in cc_lookup.items() if ccs])
            total_ccs = sum(len(ccs) for ccs in cc_lookup.values())
            logger.info(f"Found cellular components for {drugs_with_ccs}/{len(drug_names)} drugs, {total_ccs} total components")
            
            # Fallback data - get terms from database for text matching if needed
            logger.info("Retrieving entity names for text matching fallback...")
            
            # Get sets of all entity names directly from the database
            all_genes_query = "MATCH (g:gene_protein) RETURN g.name AS name"
            all_bp_query = "MATCH (bp:biological_process) RETURN bp.name AS name"
            all_mf_query = "MATCH (mf:molecular_function) RETURN mf.name AS name"
            
            all_genes = set(r['name'] for r in neo4j_client.execute_query(all_genes_query))
            all_bps = set(r['name'] for r in neo4j_client.execute_query(all_bp_query))
            all_mfs = set(r['name'] for r in neo4j_client.execute_query(all_mf_query))
            
            # Get cellular component names for fallback
            all_cc_query = "MATCH (cc:cellular_component) RETURN cc.name AS name"
            all_ccs = set(r['name'] for r in neo4j_client.execute_query(all_cc_query))
            
            logger.info(f"Loaded {len(all_genes)} genes, {len(all_bps)} biological processes, " +
                      f"{len(all_mfs)} molecular functions, {len(all_ccs)} cellular components for fallback matching")
            
            # Query drug labels and MoAs from the database for more context
            logger.info("Querying for additional drug metadata...")
            drug_metadata_query = """
            MATCH (d:drug)
            WHERE d.name IN $drug_names
            OPTIONAL MATCH (d)-[:drug_class]->(c:drug_class)
            RETURN d.name AS drug,
                   d.synonyms AS synonyms,
                   d.description AS description,
                   COLLECT(DISTINCT CASE WHEN c IS NOT NULL THEN c.name END) AS drug_classes
            """
            
            try:
                drug_metadata = neo4j_client.execute_query(drug_metadata_query, {'drug_names': drug_names})
                # Process and add metadata
                metadata_lookup = {result['drug']: result for result in drug_metadata}
                
                # Add metadata to drug candidates
                for candidate in drug_candidates:
                    drug_name = candidate['drug']
                    if drug_name in metadata_lookup:
                        metadata = metadata_lookup[drug_name]
                        # Add description if available
                        if metadata.get('description'):
                            candidate['description'] = metadata['description']
                        # Add drug classes if available
                        if metadata.get('drug_classes'):
                            candidate['drug_classes'] = [c for c in metadata['drug_classes'] if c is not None]
                        # Add synonyms if available
                        if metadata.get('synonyms'):
                            candidate['synonyms'] = metadata['synonyms']
                
                logger.info(f"Added metadata for drugs from database")
            except Exception as e:
                logger.warning(f"Error querying drug metadata: {str(e)}")
            
            # Add entity data to each candidate
            for candidate in drug_candidates:
                drug_name = candidate['drug']
                
                # Direct relationship entities
                related_genes = gene_lookup.get(drug_name, [])
                related_bps = bp_lookup.get(drug_name, [])
                related_mfs = mf_lookup.get(drug_name, [])
                related_ccs = cc_lookup.get(drug_name, [])
                
                # Additional entities from string descriptions - only if we don't have enough
                if (len(related_bps) < 3 or len(related_mfs) < 3) and 'description' in candidate and candidate['description']:
                    description = candidate['description'].lower()
                    
                    # Add genes found in description - using exact matching with word boundaries
                    if len(related_genes) < 5:
                        for gene in all_genes:
                            gene_lower = gene.lower()
                            
                            # Check with word boundaries
                            if (f" {gene_lower} " in f" {description} " or
                                f" {gene_lower}," in f" {description} " or
                                f" {gene_lower}." in f" {description} " or
                                f" {gene_lower}:" in f" {description} " or
                                f" {gene_lower};" in f" {description} " or
                                f" {gene_lower})" in f" {description} " or
                                f"({gene_lower} " in f" {description} " or
                                f" {gene_lower}\n" in f" {description} " or
                                description.startswith(gene_lower + " ")):
                                
                                if gene not in related_genes:
                                    related_genes.append(gene)
                    
                    # Add biological processes found in description - improved matching
                    if len(related_bps) < 3:
                        for bp in all_bps:
                            if len(bp) > 5:  # Only consider longer terms to avoid false positives
                                bp_lower = bp.lower()
                                
                                # Try more sophisticated matching
                                if (f" {bp_lower} " in f" {description} " or 
                                    f" {bp_lower}," in f" {description} " or
                                    f" {bp_lower}." in f" {description} " or
                                    f" {bp_lower}:" in f" {description} " or
                                    f" {bp_lower};" in f" {description}"):
                                    
                                    if bp not in related_bps:
                                        related_bps.append(bp)
                                
                                # Try token-based matching for multi-word terms
                                elif len(bp_lower.split()) > 1:
                                    bp_tokens = set(bp_lower.split())
                                    desc_tokens = set(description.split())
                                    common_tokens = bp_tokens.intersection(desc_tokens)
                                    
                                    # If most words match (>65%), consider it a match
                                    if len(common_tokens) >= max(2, len(bp_tokens) * 0.65):
                                        if bp not in related_bps:
                                            related_bps.append(bp)
                    
                    # Add molecular functions found in description - improved matching
                    if len(related_mfs) < 3:
                        for mf in all_mfs:
                            if len(mf) > 5:  # Only consider longer terms to avoid false positives
                                mf_lower = mf.lower()
                                
                                # Try more sophisticated matching
                                if (f" {mf_lower} " in f" {description} " or 
                                    f" {mf_lower}," in f" {description} " or
                                    f" {mf_lower}." in f" {description} " or
                                    f" {mf_lower}:" in f" {description} " or
                                    f" {mf_lower};" in f" {description}"):
                                    
                                    if mf not in related_mfs:
                                        related_mfs.append(mf)
                                
                                # Try token-based matching for multi-word terms
                                elif len(mf_lower.split()) > 1:
                                    mf_tokens = set(mf_lower.split())
                                    desc_tokens = set(description.split())
                                    common_tokens = mf_tokens.intersection(desc_tokens)
                                    
                                    # If most words match (>65%), consider it a match
                                    if len(common_tokens) >= max(2, len(mf_tokens) * 0.65):
                                        if mf not in related_mfs:
                                            related_mfs.append(mf)
                
                # Find additional cellular components in description
                if len(related_ccs) < 3 and 'description' in candidate and candidate['description']:
                    description = candidate['description'].lower()
                    for cc in all_ccs:
                        if len(cc) > 5:  # Only consider longer terms to avoid false positives
                            cc_lower = cc.lower()
                            
                            # Try sophisticated matching
                            if (f" {cc_lower} " in f" {description} " or 
                                f" {cc_lower}," in f" {description} " or
                                f" {cc_lower}." in f" {description} "):
                                
                                if cc not in related_ccs:
                                    related_ccs.append(cc)
                
                # Add entity data to candidate
                candidate['related_genes'] = related_genes
                candidate['related_biological_processes'] = related_bps 
                candidate['related_molecular_functions'] = related_mfs
                candidate['related_cellular_components'] = related_ccs
            
            # If we didn't find enough BPs and MFs via relationships, try to find via direct paths
            drugs_needing_enrichment = [
                drug for drug in drug_names 
                if len(bp_lookup.get(drug, [])) < 2 or len(mf_lookup.get(drug, [])) < 2
            ]
            
            if drugs_needing_enrichment:
                logger.info(f"Trying GO term enrichment for {len(drugs_needing_enrichment)} drugs with few entities")
                
                # Query for GO terms via alternate paths with correct relationship properties
                go_query = """
                MATCH (d:drug)-[r1:drug_protein]->(g:gene_protein)
                WHERE d.name IN $drug_names AND r1.display_relation = 'target'
                
                // Find biological processes for these proteins
                OPTIONAL MATCH (g)-[r2:bioprocess_protein]->(bp:biological_process)
                WHERE r2.display_relation = 'interacts with'
                WITH d, g, COLLECT(DISTINCT CASE WHEN bp IS NOT NULL THEN bp.name END) AS bp_terms
                
                // Find molecular functions for these proteins
                OPTIONAL MATCH (g)-[r3:molfunc_protein]->(mf:molecular_function)
                WHERE r3.display_relation = 'interacts with'
                WITH d, g, bp_terms, COLLECT(DISTINCT CASE WHEN mf IS NOT NULL THEN mf.name END) AS mf_terms
                
                RETURN d.name AS drug,
                       g.name AS gene,
                       bp_terms,
                       mf_terms
                """
                
                try:
                    go_results = neo4j_client.execute_query(go_query, {'drug_names': drugs_needing_enrichment})
                    
                    # Process GO results
                    for result in go_results:
                        drug = result['drug']
                        bp_terms = [term for term in result.get('bp_terms', []) if term is not None]
                        mf_terms = [term for term in result.get('mf_terms', []) if term is not None]
                        
                        # Add to our lookups
                        if drug in bp_lookup:
                            bp_lookup[drug].extend([term for term in bp_terms if term not in bp_lookup[drug]])
                        else:
                            bp_lookup[drug] = bp_terms
                            
                        if drug in mf_lookup:
                            mf_lookup[drug].extend([term for term in mf_terms if term not in mf_lookup[drug]])
                        else:
                            mf_lookup[drug] = mf_terms
                            
                    logger.info("Added GO terms from direct annotation query")
                except Exception as e:
                    logger.warning(f"Error querying GO terms: {str(e)}")
            
            return drug_candidates
        
        finally:
            # Close Neo4j connection
            if neo4j_client:
                neo4j_client.close()
    
    def analyze_disease(self, disease_name, max_candidates=500, use_gpt=True, 
                       gpt_model='gpt-4o', gpt_weight=None, use_txgnn=True, txgnn_model='TxGNN Explorer Model',
                       txgnn_weight=None, include_indications=True, apply_qualitative=True):
        """
        Run full drug repurposing analysis on a disease
        
        Args:
            disease_name: Disease to analyze
            max_candidates: Maximum candidates to return
            use_gpt: Whether to use GPT for scoring
            gpt_model: GPT model to use
            gpt_weight: Weight for GPT scores (default from config)
            use_txgnn: Whether to use TXGNN
            txgnn_model: TXGNN model to use
            txgnn_weight: Weight for TXGNN scores (default from config)
            include_indications: Whether to include indication drugs in results
            apply_qualitative: Whether to apply qualitative analysis
            
        Returns:
            Dictionary with analysis results
        """
        txgnn_weight = txgnn_weight or Config.TXGNN_WEIGHT
        gpt_weight = gpt_weight or Config.GPT_WEIGHT
        max_candidates = max_candidates + 200  # padding for coverage
        
        # Create Neo4j client
        neo4j_client = Neo4jClient()

        try:
            # Initialize analyzers
            analyzers = {
                'gene': GeneAnalyzer(neo4j_client),
                'phenotype': PhenotypeAnalyzer(neo4j_client),
                'disease_similarity': DiseaseSimilarityAnalyzer(neo4j_client),
                'disease_hierarchy': DiseaseHierarchyAnalyzer(neo4j_client),
                'phenotype_gene': PhenotypeGeneAnalyzer(neo4j_client),
                'molecular_function': MolecularFunctionAnalyzer(neo4j_client),
                'biological_process': BiologicalProcessAnalyzer(neo4j_client),
                'combined': CombinedAnalyzer(neo4j_client)
            }
            
            # Get current indication drugs
            indication_drugs = set()
            if include_indications:
                indication_drugs = analyzers['gene'].get_indication_drugs(disease_name)
                logger.info(f"Found {len(indication_drugs)} current indication drugs for {disease_name}")
            
            # Run analyses with include_indications parameter
            logger.info(f"Running gene-based analysis for {disease_name}...")
            gene_results = analyzers['gene'].analyze(disease_name, max_candidates=max_candidates, 
                                                include_indications=include_indications)
            gene_names = analyzers['gene'].get_gene_names(disease_name)
            
            logger.info(f"Running phenotype-based analysis for {disease_name}...")
            phenotype_results = analyzers['phenotype'].analyze(disease_name, max_candidates=max_candidates,
                                                        include_indications=include_indications)
            
            analyses = {
                'disease_similarity': analyzers['disease_similarity'],
                'disease_hierarchy': analyzers['disease_hierarchy'],
                'phenotype_gene': analyzers['phenotype_gene'],
                'molecular_function': analyzers['molecular_function'],
                'biological_process': analyzers['biological_process']
            }
            
            results = {}
            for name, analyzer in analyses.items():
                logger.info(f"Running {name} analysis for {disease_name}...")
                candidates = analyzer.get_candidates(disease_name, indication_drugs=indication_drugs,
                                                include_indications=include_indications)
                results[name] = analyzer.score_candidates(candidates, max_candidates=max_candidates,
                                                    include_indications=include_indications)
            
            # Get entity names
            phenotype_names = analyzers['phenotype'].get_phenotype_names(disease_name)
            similar_disease_names = analyzers['disease_similarity'].get_similar_diseases(disease_name)
            molecular_function_names = analyzers['molecular_function'].get_molecular_functions(disease_name)
            biological_process_names = analyzers['biological_process'].get_biological_processes(disease_name)

            # Weights for combining results
            weights = Config.get_analyzer_weights()
            
            # Combine results - modified to include indication drugs
            combined_results = analyzers['combined'].combine_results(
                gene_results,
                phenotype_results,
                results['disease_similarity'],
                results['disease_hierarchy'],
                results['phenotype_gene'],
                results['molecular_function'],
                results['biological_process'],
                weights=weights,
                max_candidates=max_candidates,
                include_indications=include_indications
            )
            
            # Ensure indication drugs are properly marked in the combined results
            for result in combined_results:
                # Mark as indication if it's in our indication_drugs set
                if result['drug'] in indication_drugs:
                    result['is_indication'] = True
            
            # TXGNN Integration
            txgnn_results = []
            if use_txgnn:
                logger.info(f"Getting TXGNN scores for {disease_name}...")
                txgnn_results = self.txgnn_service.get_drug_scores(
                    disease_name=disease_name,
                    model=txgnn_model,
                    range_value=200
                )
                if txgnn_results:
                    txgnn_score_map = create_txgnn_score_map(txgnn_results)
                    combined_results = integrate_txgnn_scores(
                        combined_results,
                        txgnn_score_map,
                        txgnn_weight
                    )
                    logger.info(f"Integrated TXGNN scores with weight {txgnn_weight}")
                else:
                    logger.warning(f"No TXGNN results received for {disease_name}")
            
            # GPT Integration
            gpt_scores = None
            if use_gpt:
                logger.info(f"Getting GPT-4 scores for {disease_name}...")
                try:
                    gpt_scores = self.get_gpt_recommendations(
                        disease_name,
                        combined_results,
                        gene_names,
                        phenotype_names,
                        similar_disease_names,
                        model=gpt_model
                    )
                    if gpt_scores and 'scores' in gpt_scores and gpt_scores['scores']:
                        # Integrate GPT scores
                        combined_results = integrate_gpt_scores(
                            combined_results,
                            gpt_scores,
                            gpt_weight
                        )
                        logger.info(f"Integrated GPT scores with weight {gpt_weight}")
                    else:
                        logger.warning(f"No valid GPT scores received for {disease_name}")
                except Exception as e:
                    logger.error(f"Failed to get GPT scores: {str(e)}", exc_info=True)
                    gpt_scores = {"scores": [], "error": str(e)}
            
            # Prepare response data structure first
            response_data = {
                'disease': disease_name,
                'weights_used': weights,
                'related_genes': gene_names,
                'related_phenotypes': phenotype_names,
                'related_diseases': similar_disease_names,
                'related_molecular_functions': molecular_function_names,
                'related_biological_processes': biological_process_names,
                'indication_drugs': list(indication_drugs)
            }
            
            # Qualitative analysis integration using new KnowledgeBaseService
            if apply_qualitative:
                logger.info(f"Applying qualitative analysis for {disease_name}...")
                
                # Get the knowledge base using the new service
                kb = get_or_create_knowledge_base(disease_name)
                if not kb:
                    logger.warning(f"No knowledge base available for {disease_name}, skipping qualitative analysis")
                else:
                    # Include the knowledge base in the response
                    response_data['knowledge_base'] = kb
                    
                    # Apply qualitative analysis to top candidates
                    top_candidates = combined_results[:30]
                    
                    # Populate related entities for qualitative analysis
                    top_candidates = self.populate_drug_related_entities(top_candidates)
                    
                    qualitative_results = self.apply_qualitative_analysis(
                        disease_name,
                        top_candidates,
                        max_candidates=30
                    )
                    
                    # Update the combined results with qualitatively scored candidates
                    if qualitative_results:
                        # Replace just the top candidates that were analyzed
                        combined_results = qualitative_results + combined_results[len(qualitative_results):]
                        # Re-sort by combined score
                        combined_results.sort(key=lambda x: x.get('combined_score', 0), reverse=True)
                        response_data['qualitative_analysis_applied'] = True
                    else:
                        logger.warning("No results returned from qualitative analysis")
            
            # Add top candidates to response after qualitative analysis
            top_candidates = combined_results[:30] if combined_results else []
            response_data['top_candidates'] = top_candidates
                
            if txgnn_results:
                response_data['txgnn_candidates'] = txgnn_results
                response_data['txgnn_weight'] = txgnn_weight
            
            if gpt_scores:
                response_data['gpt_scores'] = gpt_scores
                response_data['gpt_weight'] = gpt_weight
            
            # Save results
            output_filename = f"{disease_name.replace(' ', '_')}_combined_repurposing_candidates.json"
            with open(output_filename, 'w') as f:
                json.dump(response_data, f, indent=2)
            
            return response_data
            
        finally:
            # Clean up analyzers
            if 'analyzers' in locals():
                for analyzer in analyzers.values():
                    analyzer.close()
            
            # Close Neo4j connection
            if neo4j_client:
                neo4j_client.close()

    def top_drugs_for_biological_process(self, disease_id, limit=50):
        """Return top drugs for the biological process related to the disease."""
        results = []
        try:
            query = """
            MATCH (d:Disease {id: $disease_id})-[:HAS_PHENOTYPE]->(p:Phenotype)<-[:ASSOCIATED_WITH]-(g:Gene)
            MATCH path = (g)-[:PARTICIPATES_IN]->(bp:BiologicalProcess)<-[:PERTURBS]-(dr:Drug)
            WHERE dr.drugbank_id IS NOT NULL AND g.name IS NOT NULL AND bp.go_id IS NOT NULL AND bp.name IS NOT NULL
            WITH dr, g, bp, COUNT(g) AS gene_count, COLLECT(g.name) AS genes
            OPTIONAL MATCH (dr)-[r:INDICATION_FOR]->(:Disease)
            WITH dr, g, bp, gene_count, genes, COUNT(r) AS indication_count
            RETURN dr.drugbank_id AS drug_id, 
                   dr.name AS drug_name,
                   bp.go_id AS bp_id,
                   bp.name AS biological_process,
                   gene_count AS score,
                   genes,
                   indication_count
            ORDER BY score DESC, indication_count ASC
            LIMIT $limit
            """
            result = self.neo4j_client.query(query, {"disease_id": disease_id, "limit": limit})
            if result:
                for record in result:
                    results.append({
                        "drug_id": record["drug_id"],
                        "drug_name": record["drug_name"],
                        "biological_process": record["biological_process"],
                        "biological_process_id": record["bp_id"],
                        "score": record["score"],
                        "genes": record["genes"],
                        "indication_count": record["indication_count"] or 0  # Handle null values
                    })
                
                # Count number of unique drugs in results
                unique_drugs = set([r["drug_id"] for r in results if r["drug_id"]])
                unique_processes = set([r["biological_process_id"] for r in results if r["biological_process_id"]])
                
                logging.info(f"Found {len(results)} results for disease {disease_id} with {len(unique_drugs)} unique drugs and {len(unique_processes)} biological processes")
        except Exception as e:
            logging.error(f"Error querying biological processes for disease {disease_id}: {str(e)}")
        
        return results

    def top_drugs_for_molecular_function(self, disease_id, limit=50):
        """Return top drugs for the molecular function related to the disease."""
        results = []
        try:
            query = """
            MATCH (d:Disease {id: $disease_id})-[:HAS_PHENOTYPE]->(p:Phenotype)<-[:ASSOCIATED_WITH]-(g:Gene)
            MATCH path = (g)-[:PERFORMS]->(mf:MolecularFunction)<-[:PERTURBS]-(dr:Drug)
            WHERE dr.drugbank_id IS NOT NULL AND g.name IS NOT NULL AND mf.go_id IS NOT NULL AND mf.name IS NOT NULL
            WITH dr, g, mf, COUNT(g) AS gene_count, COLLECT(g.name) AS genes
            OPTIONAL MATCH (dr)-[r:INDICATION_FOR]->(:Disease)
            WITH dr, g, mf, gene_count, genes, COUNT(r) AS indication_count
            RETURN dr.drugbank_id AS drug_id, 
                   dr.name AS drug_name,
                   mf.go_id AS mf_id,
                   mf.name AS molecular_function,
                   gene_count AS score,
                   genes,
                   indication_count
            ORDER BY score DESC, indication_count ASC
            LIMIT $limit
            """
            result = self.neo4j_client.query(query, {"disease_id": disease_id, "limit": limit})
            if result:
                for record in result:
                    results.append({
                        "drug_id": record["drug_id"],
                        "drug_name": record["drug_name"],
                        "molecular_function": record["molecular_function"],
                        "molecular_function_id": record["mf_id"],
                        "score": record["score"],
                        "genes": record["genes"],
                        "indication_count": record["indication_count"] or 0  # Handle null values
                    })
                
                # Count number of unique drugs in results
                unique_drugs = set([r["drug_id"] for r in results if r["drug_id"]])
                unique_functions = set([r["molecular_function_id"] for r in results if r["molecular_function_id"]])
                
                logging.info(f"Found {len(results)} results for disease {disease_id} with {len(unique_drugs)} unique drugs and {len(unique_functions)} molecular functions")
        except Exception as e:
            logging.error(f"Error querying molecular functions for disease {disease_id}: {str(e)}")
        
        return results

    def top_drugs_for_cellular_component(self, disease_id, limit=50):
        """Return top drugs for the cellular component related to the disease."""
        results = []
        try:
            query = """
            MATCH (d:Disease {id: $disease_id})-[:HAS_PHENOTYPE]->(p:Phenotype)<-[:ASSOCIATED_WITH]-(g:Gene)
            MATCH path = (g)-[:LOCATED_IN]->(cc:CellularComponent)<-[:PERTURBS]-(dr:Drug)
            WHERE dr.drugbank_id IS NOT NULL AND g.name IS NOT NULL AND cc.go_id IS NOT NULL AND cc.name IS NOT NULL
            WITH dr, g, cc, COUNT(g) AS gene_count, COLLECT(g.name) AS genes
            OPTIONAL MATCH (dr)-[r:INDICATION_FOR]->(:Disease)
            WITH dr, g, cc, gene_count, genes, COUNT(r) AS indication_count
            RETURN dr.drugbank_id AS drug_id, 
                   dr.name AS drug_name,
                   cc.go_id AS cc_id,
                   cc.name AS cellular_component,
                   gene_count AS score,
                   genes,
                   indication_count
            ORDER BY score DESC, indication_count ASC
            LIMIT $limit
            """
            result = self.neo4j_client.query(query, {"disease_id": disease_id, "limit": limit})
            if result:
                for record in result:
                    results.append({
                        "drug_id": record["drug_id"],
                        "drug_name": record["drug_name"],
                        "cellular_component": record["cellular_component"],
                        "cellular_component_id": record["cc_id"],
                        "score": record["score"],
                        "genes": record["genes"],
                        "indication_count": record["indication_count"] or 0  # Handle null values
                    })
                
                # Count number of unique drugs in results
                unique_drugs = set([r["drug_id"] for r in results if r["drug_id"]])
                unique_components = set([r["cellular_component_id"] for r in results if r["cellular_component_id"]])
                
                logging.info(f"Found {len(results)} results for disease {disease_id} with {len(unique_drugs)} unique drugs and {len(unique_components)} cellular components")
        except Exception as e:
            logging.error(f"Error querying cellular components for disease {disease_id}: {str(e)}")
        
        return results