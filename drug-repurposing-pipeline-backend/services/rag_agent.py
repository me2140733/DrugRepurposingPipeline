# services/rag_agent.py

from typing import Dict, Any, List
from langchain_openai import AzureOpenAIEmbeddings, ChatOpenAI
from langchain_pinecone import PineconeVectorStore
from langchain.chains import ConversationalRetrievalChain
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
import logging
from pinecone import Pinecone

logger = logging.getLogger(__name__)

class RAGAgent:
    def __init__(self, azure_endpoint: str, azure_api_key: str, azure_api_version: str, embedding_deployment: str,
                 k2think_api_key: str, k2think_base_url: str, llm_model: str, 
                 pinecone_api_key: str, index_name: str):
        """Initialize the RAG agent with Azure OpenAI for embeddings and K2 Think for LLM"""
        try:
            # Initialize embeddings with Azure OpenAI
            self.embeddings = AzureOpenAIEmbeddings(
                azure_endpoint=azure_endpoint,
                api_key=azure_api_key,
                api_version=azure_api_version,
                azure_deployment=embedding_deployment,
            )
            
            # Initialize vector store
            self.vectorstore = PineconeVectorStore(
                pinecone_api_key=pinecone_api_key,
                index_name=index_name,
                embedding=self.embeddings
            )
            
            # Set up retriever
            self.retriever = self.vectorstore.as_retriever(
                search_kwargs={"k": 5}  # Retrieve top 5 most relevant chunks
            )
            
            # Set up the RAG chain with K2 Think
            self._setup_rag_chain(k2think_api_key, k2think_base_url, llm_model)
            
        except Exception as e:
            logger.error(f"Error initializing RAG agent: {e}")
            raise

    def _setup_rag_chain(self, k2think_api_key: str, k2think_base_url: str, llm_model: str):
        """Set up the RAG chain with custom prompts"""
        system_template = """You are a biomedical research expert assistant. Answer questions based on the provided research paper excerpts.
        Use the following guidelines:
        
        1. Answer specifically based on the provided research context
        2. Cite specific papers when providing information (using their titles)
        3. If the papers provide conflicting information, acknowledge and explain the differences
        4. If the answer cannot be fully derived from the provided papers, clearly state this
        5. If relevant, mention study limitations or confidence levels in the findings
        6. Use clear scientific language while remaining accessible
        
        Context from research papers:
        {context}
        
        Remember to answer based on the research context while maintaining scientific accuracy.
        """

        human_template = "{question}"

        messages = [
            SystemMessagePromptTemplate.from_template(system_template),
            HumanMessagePromptTemplate.from_template(human_template)
        ]
        
        qa_prompt = ChatPromptTemplate.from_messages(messages)
        
        # Use K2 Think for LLM
        llm = ChatOpenAI(
            api_key=k2think_api_key,
            base_url=k2think_base_url,
            model=llm_model,
            temperature=0.1,  # Lower temperature for more focused responses
        )
        
        self.chain = ConversationalRetrievalChain.from_llm(
            llm=llm,
            retriever=self.retriever,
            combine_docs_chain_kwargs={'prompt': qa_prompt},
            return_source_documents=True  # Return source documents for citation
        )

    def query(self, question: str, chat_history: List = None) -> Dict[str, Any]:
        """Process a query and return answer with sources"""
        try:
            if chat_history is None:
                chat_history = []
            
            # Get response from chain
            response = self.chain.invoke({
                "question": question,
                "chat_history": chat_history
            })
            
            # Extract source information
            sources = []
            if response.get('source_documents'):
                for doc in response['source_documents']:
                    metadata = doc.metadata
                    if metadata.get('title'):
                        sources.append({
                            'title': metadata['title'],
                            'authors': metadata.get('authors', []),
                            'journal': metadata.get('journal', ''),
                            'publication_date': metadata.get('publication_date', '')
                        })
            
            return {
                'answer': response['answer'],
                'sources': sources
            }
            
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            raise

    def get_relevant_chunks(self, question: str, k: int = 5) -> List[Dict]:
        """Get the most relevant chunks for a question without generating an answer"""
        try:
            # Get embedding for question
            query_embedding = self.embeddings.embed_query(question)
            
            # Search in vector store
            results = self.vectorstore.similarity_search(
                question,
                k=k,
                include_metadata=True
            )
            
            return [{
                'chunk': doc.page_content,
                'metadata': doc.metadata
            } for doc in results]
            
        except Exception as e:
            logger.error(f"Error retrieving relevant chunks: {e}")
            raise